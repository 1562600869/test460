#!/usr/bin/env python3
import json
import os
import re
import time
import uuid
import urllib.parse
from http.server import HTTPServer, BaseHTTPRequestHandler
from datetime import datetime

import database

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, 'static')
TEMPLATE_DIR = os.path.join(BASE_DIR, 'templates')

sessions = {}

class RequestHandler(BaseHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        self._pending_cookies = []
        super().__init__(*args, **kwargs)

    def log_message(self, format, *args):
        pass

    def _get_session(self):
        cookie = self.headers.get('Cookie', '')
        session_id = None
        for part in cookie.split(';'):
            part = part.strip()
            if part.startswith('session_id='):
                session_id = part[11:]
                break
        if session_id and session_id in sessions:
            session = sessions[session_id]
            if time.time() - session.get('last_active', 0) < 86400 * 7:
                session['last_active'] = time.time()
                return session_id, session
        return None, None

    def _set_session(self, user):
        session_id = str(uuid.uuid4())
        sessions[session_id] = {
            'user_id': user['id'],
            'username': user['username'],
            'created_at': time.time(),
            'last_active': time.time()
        }
        expires = time.strftime('%a, %d %b %Y %H:%M:%S GMT', time.gmtime(time.time() + 86400 * 7))
        self._pending_cookies.append(f'session_id={session_id}; Path=/; Expires={expires}; HttpOnly')
        return session_id

    def _clear_session(self):
        cookie = self.headers.get('Cookie', '')
        session_id = None
        for part in cookie.split(';'):
            part = part.strip()
            if part.startswith('session_id='):
                session_id = part[11:]
                break
        if session_id and session_id in sessions:
            del sessions[session_id]
        self._pending_cookies.append('session_id=; Path=/; Expires=Thu, 01 Jan 1970 00:00:00 GMT; HttpOnly')

    def _send_pending_cookies(self):
        for cookie in self._pending_cookies:
            self.send_header('Set-Cookie', cookie)
        self._pending_cookies = []

    def _current_user(self):
        _, session = self._get_session()
        return session if session else None

    def _send_json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self._send_pending_cookies()
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_html(self, html, status=200):
        body = html.encode('utf-8')
        self.send_response(status)
        self._send_pending_cookies()
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_static(self, path):
        full_path = os.path.join(STATIC_DIR, path.lstrip('/'))
        if not os.path.isfile(full_path) or not full_path.startswith(STATIC_DIR):
            self._send_error(404, 'Not Found')
            return
        ext = os.path.splitext(full_path)[1].lower()
        content_types = {
            '.js': 'application/javascript; charset=utf-8',
            '.css': 'text/css; charset=utf-8',
            '.png': 'image/png',
            '.jpg': 'image/jpeg',
            '.gif': 'image/gif',
            '.svg': 'image/svg+xml'
        }
        ctype = content_types.get(ext, 'application/octet-stream')
        with open(full_path, 'rb') as f:
            body = f.read()
        self.send_response(200)
        self._send_pending_cookies()
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_error(self, status, message):
        data = {'error': message}
        self._send_json(data, status)

    def _read_body(self):
        length = int(self.headers.get('Content-Length', 0))
        if length == 0:
            return None
        body = self.rfile.read(length).decode('utf-8')
        if self.headers.get('Content-Type', '').startswith('application/json'):
            return json.loads(body)
        return urllib.parse.parse_qs(body)

    def _render_template(self, template_name, context=None):
        context = context or {}
        user = self._current_user()
        context['current_user'] = user if user else None
        template_path = os.path.join(TEMPLATE_DIR, template_name)
        with open(template_path, 'r', encoding='utf-8') as f:
            html = f.read()
        for key, value in context.items():
            if value is None:
                value = ''
            html = html.replace('{{ ' + key + ' }}', str(value))
        return html

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        query = urllib.parse.parse_qs(parsed.query)

        if path.startswith('/static/'):
            self._send_static(path[7:])
            return

        if path == '/':
            self._send_html(self._render_template('index.html'))
            return

        if path == '/ask':
            user = self._current_user()
            if not user:
                self.send_response(302)
                self._send_pending_cookies()
                self.send_header('Location', '/login')
                self.end_headers()
                return
            self._send_html(self._render_template('ask.html'))
            return

        if path == '/login':
            self._send_html(self._render_template('login.html'))
            return

        if path == '/register':
            self._send_html(self._render_template('register.html'))
            return

        if path == '/tags':
            self._send_html(self._render_template('tags.html'))
            return

        if path.startswith('/question/'):
            try:
                q_id = int(path.split('/')[2])
                self._send_html(self._render_template('question.html', {'question_id': q_id}))
            except (ValueError, IndexError):
                self._send_error(404, 'Not Found')
            return

        if path.startswith('/user/'):
            try:
                u_id = int(path.split('/')[2])
                self._send_html(self._render_template('user.html', {'user_id': u_id}))
            except (ValueError, IndexError):
                self._send_error(404, 'Not Found')
            return

        if path == '/api/me':
            user = self._current_user()
            self._send_json({'user': user})
            return

        if path == '/api/questions':
            sort = query.get('sort', ['newest'])[0]
            tag = query.get('tag', [None])[0]
            user = self._current_user()
            user_id = user['user_id'] if user else 0
            questions = database.get_questions(sort=sort, tag=tag)
            for q in questions:
                q['tags_list'] = [t.strip() for t in q['tags'].split(',') if t.strip()]
                q['created_at_str'] = datetime.fromtimestamp(q['created_at']).strftime('%Y-%m-%d %H:%M')
            self._send_json({'questions': questions, 'current_user_id': user_id})
            return

        if path.startswith('/api/question/'):
            try:
                q_id = int(path.split('/')[3])
                user = self._current_user()
                user_id = user['user_id'] if user else 0
                q = database.get_question(q_id, user_id)
                if not q:
                    self._send_error(404, 'Question not found')
                    return
                q['tags_list'] = [t.strip() for t in q['tags'].split(',') if t.strip()]
                q['created_at_str'] = datetime.fromtimestamp(q['created_at']).strftime('%Y-%m-%d %H:%M')
                answers = database.get_answers(q_id, user_id)
                for a in answers:
                    a['created_at_str'] = datetime.fromtimestamp(a['created_at']).strftime('%Y-%m-%d %H:%M')
                self._send_json({'question': q, 'answers': answers, 'current_user_id': user_id})
            except (ValueError, IndexError):
                self._send_error(404, 'Not Found')
            return

        if path == '/api/tags':
            tags = database.get_tags()
            self._send_json({'tags': [{'name': t[0], 'count': t[1]} for t in tags]})
            return

        if path.startswith('/api/user/'):
            try:
                u_id = int(path.split('/')[3])
                user = database.get_user(u_id)
                if not user:
                    self._send_error(404, 'User not found')
                    return
                user['created_at_str'] = datetime.fromtimestamp(user['created_at']).strftime('%Y-%m-%d')
                questions = database.get_user_questions(u_id)
                for q in questions:
                    q['created_at_str'] = datetime.fromtimestamp(q['created_at']).strftime('%Y-%m-%d %H:%M')
                    q['tags_list'] = [t.strip() for t in q['tags'].split(',') if t.strip()]
                answers = database.get_user_answers(u_id)
                for a in answers:
                    a['created_at_str'] = datetime.fromtimestamp(a['created_at']).strftime('%Y-%m-%d %H:%M')
                self._send_json({'user': user, 'questions': questions, 'answers': answers})
            except (ValueError, IndexError):
                self._send_error(404, 'Not Found')
            return

        self._send_error(404, 'Not Found')

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        body = self._read_body()

        if path == '/api/register':
            username = body.get('username') if isinstance(body, dict) else (body.get('username', [''])[0] if body else '')
            password = body.get('password') if isinstance(body, dict) else (body.get('password', [''])[0] if body else '')
            if not username or not password:
                self._send_error(400, '用户名和密码不能为空')
                return
            if len(username) < 2 or len(username) > 20:
                self._send_error(400, '用户名长度2-20')
                return
            if len(password) < 4:
                self._send_error(400, '密码至少4位')
                return
            user = database.register_user(username, password)
            if not user:
                self._send_error(400, '用户名已存在')
                return
            self._set_session(user)
            self._send_json({'success': True, 'user': user})
            return

        if path == '/api/login':
            username = body.get('username') if isinstance(body, dict) else (body.get('username', [''])[0] if body else '')
            password = body.get('password') if isinstance(body, dict) else (body.get('password', [''])[0] if body else '')
            if not username or not password:
                self._send_error(400, '用户名和密码不能为空')
                return
            user = database.login_user(username, password)
            if not user:
                self._send_error(400, '用户名或密码错误')
                return
            self._set_session(user)
            self._send_json({'success': True, 'user': user})
            return

        if path == '/api/logout':
            self._clear_session()
            self._send_json({'success': True})
            return

        user = self._current_user()
        if not user:
            self._send_error(401, '请先登录')
            return
        user_id = user['user_id']

        if path == '/api/questions':
            title = body.get('title') if isinstance(body, dict) else (body.get('title', [''])[0] if body else '')
            content = body.get('content') if isinstance(body, dict) else (body.get('content', [''])[0] if body else '')
            tags = body.get('tags') if isinstance(body, dict) else (body.get('tags', [''])[0] if body else '')
            if not title or not content:
                self._send_error(400, '标题和内容不能为空')
                return
            if len(title) < 5 or len(title) > 200:
                self._send_error(400, '标题长度5-200')
                return
            if len(content) < 10:
                self._send_error(400, '内容至少10个字符')
                return
            tags = re.sub(r'[^a-zA-Z0-9_\u4e00-\u9fa5,]', '', tags)
            tag_list = [t.strip() for t in tags.split(',') if t.strip()]
            if not tag_list:
                self._send_error(400, '至少需要一个标签')
                return
            if len(tag_list) > 5:
                self._send_error(400, '最多5个标签')
                return
            q_id = database.create_question(user_id, title, content, ','.join(tag_list))
            self._send_json({'success': True, 'question_id': q_id})
            return

        if path.startswith('/api/question/') and '/answer' in path:
            try:
                q_id = int(path.split('/')[3])
                content = body.get('content') if isinstance(body, dict) else (body.get('content', [''])[0] if body else '')
                if not content or len(content) < 5:
                    self._send_error(400, '回答至少5个字符')
                    return
                a_id = database.create_answer(q_id, user_id, content)
                self._send_json({'success': True, 'answer_id': a_id})
            except (ValueError, IndexError):
                self._send_error(404, 'Not Found')
            return

        if path.startswith('/api/vote/question/'):
            try:
                q_id = int(path.split('/')[4])
                vote_type = body.get('vote_type') if isinstance(body, dict) else int(body.get('vote_type', ['0'])[0] if body else 0)
                if vote_type not in (1, -1):
                    self._send_error(400, '无效投票类型')
                    return
                success, data = database.vote_question(q_id, user_id, vote_type)
                if not success:
                    self._send_error(400, data)
                    return
                self._send_json({'success': True, 'votes': data})
            except (ValueError, IndexError):
                self._send_error(404, 'Not Found')
            return

        if path.startswith('/api/vote/answer/'):
            try:
                a_id = int(path.split('/')[4])
                vote_type = body.get('vote_type') if isinstance(body, dict) else int(body.get('vote_type', ['0'])[0] if body else 0)
                if vote_type not in (1, -1):
                    self._send_error(400, '无效投票类型')
                    return
                success, data = database.vote_answer(a_id, user_id, vote_type)
                if not success:
                    self._send_error(400, data)
                    return
                self._send_json({'success': True, 'votes': data})
            except (ValueError, IndexError):
                self._send_error(404, 'Not Found')
            return

        if path.startswith('/api/accept/'):
            try:
                a_id = int(path.split('/')[3])
                success, error = database.accept_answer(a_id, user_id)
                if not success:
                    self._send_error(400, error)
                    return
                self._send_json({'success': True})
            except (ValueError, IndexError):
                self._send_error(404, 'Not Found')
            return

        self._send_error(404, 'Not Found')

def main():
    database.migrate_db()
    database.init_db()
    port = 8080
    print(f'Server running at http://localhost:{port}')
    server = HTTPServer(('', port), RequestHandler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\nServer stopped.')
        server.server_close()

if __name__ == '__main__':
    main()
