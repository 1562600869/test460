import sqlite3
import hashlib
import time
import os

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'qna.db')

def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys = ON')
    return conn

def hash_password(password):
    return hashlib.sha256(password.encode('utf-8')).hexdigest()

def init_db():
    conn = get_conn()
    c = conn.cursor()

    c.execute('''
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        created_at INTEGER NOT NULL
    )
    ''')

    c.execute('''
    CREATE TABLE IF NOT EXISTS questions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        content TEXT NOT NULL,
        tags TEXT NOT NULL,
        upvotes INTEGER DEFAULT 0,
        downvotes INTEGER DEFAULT 0,
        answer_count INTEGER DEFAULT 0,
        heat INTEGER DEFAULT 0,
        accepted_answer_id INTEGER,
        created_at INTEGER NOT NULL,
        updated_at INTEGER NOT NULL,
        FOREIGN KEY (user_id) REFERENCES users (id)
    )
    ''')

    c.execute('''
    CREATE TABLE IF NOT EXISTS answers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        question_id INTEGER NOT NULL,
        user_id INTEGER NOT NULL,
        content TEXT NOT NULL,
        upvotes INTEGER DEFAULT 0,
        downvotes INTEGER DEFAULT 0,
        is_accepted INTEGER DEFAULT 0,
        created_at INTEGER NOT NULL,
        FOREIGN KEY (question_id) REFERENCES questions (id),
        FOREIGN KEY (user_id) REFERENCES users (id)
    )
    ''')

    c.execute('''
    CREATE TABLE IF NOT EXISTS question_votes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        question_id INTEGER NOT NULL,
        user_id INTEGER NOT NULL,
        question_author_id INTEGER NOT NULL,
        vote_type INTEGER NOT NULL,
        created_at INTEGER NOT NULL,
        UNIQUE(question_id, user_id),
        CHECK(user_id != question_author_id),
        FOREIGN KEY (question_id) REFERENCES questions (id),
        FOREIGN KEY (user_id) REFERENCES users (id)
    )
    ''')

    c.execute('''
    CREATE TABLE IF NOT EXISTS answer_votes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        answer_id INTEGER NOT NULL,
        user_id INTEGER NOT NULL,
        answer_author_id INTEGER NOT NULL,
        vote_type INTEGER NOT NULL,
        created_at INTEGER NOT NULL,
        UNIQUE(answer_id, user_id),
        CHECK(user_id != answer_author_id),
        FOREIGN KEY (answer_id) REFERENCES answers (id),
        FOREIGN KEY (user_id) REFERENCES users (id)
    )
    ''')

    c.execute('CREATE INDEX IF NOT EXISTS idx_questions_created ON questions(created_at)')
    c.execute('CREATE INDEX IF NOT EXISTS idx_questions_answer_count ON questions(answer_count)')
    c.execute('CREATE INDEX IF NOT EXISTS idx_questions_heat ON questions(heat)')
    c.execute('CREATE INDEX IF NOT EXISTS idx_answers_question ON answers(question_id)')

    conn.commit()
    conn.close()

def calculate_hot_score(q):
    vote_score = q['upvotes'] - q['downvotes']
    return vote_score * 10 + q['answer_count'] * 5 + q['created_at'] / 10000000000

def _update_question_heat(conn, question_id):
    conn.execute('''
        UPDATE questions
        SET heat = answer_count * 2 + (upvotes - downvotes)
        WHERE id = ?
    ''', (question_id,))

def _recalculate_all_heat(conn):
    conn.execute('''
        UPDATE questions
        SET heat = answer_count * 2 + (upvotes - downvotes)
    ''')

def _column_exists(conn, table_name, column_name):
    row = conn.execute(
        "SELECT COUNT(*) as cnt FROM pragma_table_info(?) WHERE name = ?",
        (table_name, column_name)
    ).fetchone()
    return row['cnt'] > 0

def migrate_db():
    if not os.path.exists(DB_PATH):
        return
    conn = get_conn()
    try:
        if not _column_exists(conn, 'questions', 'heat'):
            conn.execute('ALTER TABLE questions ADD COLUMN heat INTEGER DEFAULT 0')

        if not _column_exists(conn, 'question_votes', 'question_author_id'):
            conn.execute('ALTER TABLE question_votes RENAME TO question_votes_old')
            conn.execute('''
                CREATE TABLE question_votes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    question_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    question_author_id INTEGER NOT NULL,
                    vote_type INTEGER NOT NULL,
                    created_at INTEGER NOT NULL,
                    UNIQUE(question_id, user_id),
                    CHECK(user_id != question_author_id),
                    FOREIGN KEY (question_id) REFERENCES questions (id),
                    FOREIGN KEY (user_id) REFERENCES users (id)
                )
            ''')
            conn.execute('''
                INSERT INTO question_votes (id, question_id, user_id, question_author_id, vote_type, created_at)
                SELECT v.id, v.question_id, v.user_id, q.user_id, v.vote_type, v.created_at
                FROM question_votes_old v
                JOIN questions q ON v.question_id = q.id
                WHERE v.user_id != q.user_id
            ''')
            conn.execute('DROP TABLE question_votes_old')

        if not _column_exists(conn, 'answer_votes', 'answer_author_id'):
            conn.execute('ALTER TABLE answer_votes RENAME TO answer_votes_old')
            conn.execute('''
                CREATE TABLE answer_votes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    answer_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    answer_author_id INTEGER NOT NULL,
                    vote_type INTEGER NOT NULL,
                    created_at INTEGER NOT NULL,
                    UNIQUE(answer_id, user_id),
                    CHECK(user_id != answer_author_id),
                    FOREIGN KEY (answer_id) REFERENCES answers (id),
                    FOREIGN KEY (user_id) REFERENCES users (id)
                )
            ''')
            conn.execute('''
                INSERT INTO answer_votes (id, answer_id, user_id, answer_author_id, vote_type, created_at)
                SELECT v.id, v.answer_id, v.user_id, a.user_id, v.vote_type, v.created_at
                FROM answer_votes_old v
                JOIN answers a ON v.answer_id = a.id
                WHERE v.user_id != a.user_id
            ''')
            conn.execute('DROP TABLE answer_votes_old')

        _recalculate_all_heat(conn)

        try:
            conn.execute('CREATE INDEX IF NOT EXISTS idx_questions_heat ON questions(heat)')
        except Exception:
            pass

        conn.commit()
    finally:
        conn.close()

def register_user(username, password):
    conn = get_conn()
    try:
        now = int(time.time())
        conn.execute(
            'INSERT INTO users (username, password_hash, created_at) VALUES (?, ?, ?)',
            (username, hash_password(password), now)
        )
        conn.commit()
        user_id = conn.execute('SELECT last_insert_rowid()').fetchone()[0]
        return {'id': user_id, 'username': username}
    except sqlite3.IntegrityError:
        return None
    finally:
        conn.close()

def login_user(username, password):
    conn = get_conn()
    try:
        row = conn.execute(
            'SELECT id, username FROM users WHERE username = ? AND password_hash = ?',
            (username, hash_password(password))
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()

def get_user(user_id):
    conn = get_conn()
    try:
        row = conn.execute('SELECT id, username, created_at FROM users WHERE id = ?', (user_id,)).fetchone()
        if not row:
            return None
        user = dict(row)
        q_count = conn.execute('SELECT COUNT(*) FROM questions WHERE user_id = ?', (user_id,)).fetchone()[0]
        a_count = conn.execute('SELECT COUNT(*) FROM answers WHERE user_id = ?', (user_id,)).fetchone()[0]
        q_votes = conn.execute('SELECT COALESCE(SUM(upvotes - downvotes), 0) FROM questions WHERE user_id = ?', (user_id,)).fetchone()[0]
        a_votes = conn.execute('SELECT COALESCE(SUM(upvotes - downvotes), 0) FROM answers WHERE user_id = ?', (user_id,)).fetchone()[0]
        user['question_count'] = q_count
        user['answer_count'] = a_count
        user['total_votes'] = q_votes + a_votes
        return user
    finally:
        conn.close()

def create_question(user_id, title, content, tags):
    conn = get_conn()
    try:
        now = int(time.time())
        cur = conn.execute(
            'INSERT INTO questions (user_id, title, content, tags, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)',
            (user_id, title, content, tags, now, now)
        )
        q_id = cur.lastrowid
        _update_question_heat(conn, q_id)
        conn.commit()
        return q_id
    finally:
        conn.close()

def get_questions(sort='newest', tag=None, limit=50, offset=0):
    conn = get_conn()
    try:
        query = '''
        SELECT q.*, u.username,
               (SELECT vote_type FROM question_votes v WHERE v.question_id = q.id AND v.user_id = 0) as user_vote
        FROM questions q
        JOIN users u ON q.user_id = u.id
        '''
        params = []
        where = []
        if tag:
            where.append('q.tags LIKE ?')
            params.append('%' + tag + '%')
        if where:
            query += ' WHERE ' + ' AND '.join(where)
        if sort == 'newest':
            query += ' ORDER BY q.created_at DESC'
        elif sort == 'unanswered':
            if where:
                query += ' AND q.answer_count = 0 ORDER BY q.created_at DESC'
            else:
                query += ' WHERE q.answer_count = 0 ORDER BY q.created_at DESC'
        else:
            if where:
                query += ' ORDER BY q.heat DESC, q.created_at DESC'
            else:
                query += ' ORDER BY q.heat DESC, q.created_at DESC'
        query += ' LIMIT ? OFFSET ?'
        params.extend([limit, offset])
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()

def get_question(q_id, current_user_id=0):
    conn = get_conn()
    try:
        row = conn.execute('''
            SELECT q.*, u.username
            FROM questions q JOIN users u ON q.user_id = u.id
            WHERE q.id = ?
        ''', (q_id,)).fetchone()
        if not row:
            return None
        q = dict(row)
        if current_user_id:
            vote_row = conn.execute(
                'SELECT vote_type FROM question_votes WHERE question_id = ? AND user_id = ?',
                (q_id, current_user_id)
            ).fetchone()
            q['user_vote'] = vote_row['vote_type'] if vote_row else 0
        else:
            q['user_vote'] = 0
        return q
    finally:
        conn.close()

def create_answer(question_id, user_id, content):
    conn = get_conn()
    try:
        now = int(time.time())
        cur = conn.execute(
            'INSERT INTO answers (question_id, user_id, content, created_at) VALUES (?, ?, ?, ?)',
            (question_id, user_id, content, now)
        )
        a_id = cur.lastrowid
        conn.execute('UPDATE questions SET answer_count = answer_count + 1, updated_at = ? WHERE id = ?', (now, question_id))
        _update_question_heat(conn, question_id)
        conn.commit()
        return a_id
    finally:
        conn.close()

def get_answers(question_id, current_user_id=0):
    conn = get_conn()
    try:
        rows = conn.execute('''
            SELECT a.*, u.username
            FROM answers a JOIN users u ON a.user_id = u.id
            WHERE a.question_id = ?
            ORDER BY a.is_accepted DESC, (a.upvotes - a.downvotes) DESC, a.created_at ASC
        ''', (question_id,)).fetchall()
        answers = [dict(r) for r in rows]
        if current_user_id:
            for a in answers:
                vote_row = conn.execute(
                    'SELECT vote_type FROM answer_votes WHERE answer_id = ? AND user_id = ?',
                    (a['id'], current_user_id)
                ).fetchone()
                a['user_vote'] = vote_row['vote_type'] if vote_row else 0
        else:
            for a in answers:
                a['user_vote'] = 0
        return answers
    finally:
        conn.close()

def vote_question(question_id, user_id, vote_type):
    conn = get_conn()
    try:
        q = conn.execute('SELECT user_id FROM questions WHERE id = ?', (question_id,)).fetchone()
        if not q or q['user_id'] == user_id:
            return False, '不能给自己投票'
        question_author_id = q['user_id']
        existing = conn.execute(
            'SELECT id, vote_type FROM question_votes WHERE question_id = ? AND user_id = ?',
            (question_id, user_id)
        ).fetchone()
        now = int(time.time())
        if existing:
            if existing['vote_type'] == vote_type:
                conn.execute('DELETE FROM question_votes WHERE id = ?', (existing['id'],))
                if vote_type == 1:
                    conn.execute('UPDATE questions SET upvotes = upvotes - 1 WHERE id = ?', (question_id,))
                else:
                    conn.execute('UPDATE questions SET downvotes = downvotes - 1 WHERE id = ?', (question_id,))
            else:
                conn.execute('UPDATE question_votes SET vote_type = ?, created_at = ? WHERE id = ?', (vote_type, now, existing['id']))
                if vote_type == 1:
                    conn.execute('UPDATE questions SET upvotes = upvotes + 1, downvotes = downvotes - 1 WHERE id = ?', (question_id,))
                else:
                    conn.execute('UPDATE questions SET upvotes = upvotes - 1, downvotes = downvotes + 1 WHERE id = ?', (question_id,))
        else:
            conn.execute(
                'INSERT INTO question_votes (question_id, user_id, question_author_id, vote_type, created_at) VALUES (?, ?, ?, ?, ?)',
                (question_id, user_id, question_author_id, vote_type, now)
            )
            if vote_type == 1:
                conn.execute('UPDATE questions SET upvotes = upvotes + 1 WHERE id = ?', (question_id,))
            else:
                conn.execute('UPDATE questions SET downvotes = downvotes + 1 WHERE id = ?', (question_id,))
        _update_question_heat(conn, question_id)
        conn.commit()
        q = conn.execute('SELECT upvotes, downvotes FROM questions WHERE id = ?', (question_id,)).fetchone()
        return True, {'upvotes': q['upvotes'], 'downvotes': q['downvotes']}
    finally:
        conn.close()

def vote_answer(answer_id, user_id, vote_type):
    conn = get_conn()
    try:
        a = conn.execute('SELECT user_id, question_id FROM answers WHERE id = ?', (answer_id,)).fetchone()
        if not a or a['user_id'] == user_id:
            return False, '不能给自己投票'
        answer_author_id = a['user_id']
        question_id = a['question_id']
        existing = conn.execute(
            'SELECT id, vote_type FROM answer_votes WHERE answer_id = ? AND user_id = ?',
            (answer_id, user_id)
        ).fetchone()
        now = int(time.time())
        if existing:
            if existing['vote_type'] == vote_type:
                conn.execute('DELETE FROM answer_votes WHERE id = ?', (existing['id'],))
                if vote_type == 1:
                    conn.execute('UPDATE answers SET upvotes = upvotes - 1 WHERE id = ?', (answer_id,))
                else:
                    conn.execute('UPDATE answers SET downvotes = downvotes - 1 WHERE id = ?', (answer_id,))
            else:
                conn.execute('UPDATE answer_votes SET vote_type = ?, created_at = ? WHERE id = ?', (vote_type, now, existing['id']))
                if vote_type == 1:
                    conn.execute('UPDATE answers SET upvotes = upvotes + 1, downvotes = downvotes - 1 WHERE id = ?', (answer_id,))
                else:
                    conn.execute('UPDATE answers SET upvotes = upvotes - 1, downvotes = downvotes + 1 WHERE id = ?', (answer_id,))
        else:
            conn.execute(
                'INSERT INTO answer_votes (answer_id, user_id, answer_author_id, vote_type, created_at) VALUES (?, ?, ?, ?, ?)',
                (answer_id, user_id, answer_author_id, vote_type, now)
            )
            if vote_type == 1:
                conn.execute('UPDATE answers SET upvotes = upvotes + 1 WHERE id = ?', (answer_id,))
            else:
                conn.execute('UPDATE answers SET downvotes = downvotes + 1 WHERE id = ?', (answer_id,))
        _update_question_heat(conn, question_id)
        conn.commit()
        a = conn.execute('SELECT upvotes, downvotes FROM answers WHERE id = ?', (answer_id,)).fetchone()
        return True, {'upvotes': a['upvotes'], 'downvotes': a['downvotes']}
    finally:
        conn.close()

def accept_answer(answer_id, question_owner_id):
    conn = get_conn()
    try:
        conn.execute('BEGIN IMMEDIATE')

        a = conn.execute('SELECT id, question_id FROM answers WHERE id = ?', (answer_id,)).fetchone()
        if not a:
            conn.rollback()
            return False, '回答不存在'
        question_id = a['question_id']

        q = conn.execute('SELECT user_id, accepted_answer_id FROM questions WHERE id = ?', (question_id,)).fetchone()
        if not q or q['user_id'] != question_owner_id:
            conn.rollback()
            return False, '只有提问者可以采纳'

        now = int(time.time())
        if q['accepted_answer_id'] == answer_id:
            conn.execute('UPDATE answers SET is_accepted = 0 WHERE id = ?', (answer_id,))
            conn.execute('UPDATE questions SET accepted_answer_id = NULL, updated_at = ? WHERE id = ?', (now, question_id))
        else:
            conn.execute('UPDATE answers SET is_accepted = 0 WHERE question_id = ?', (question_id,))
            conn.execute('UPDATE answers SET is_accepted = 1 WHERE id = ?', (answer_id,))
            conn.execute('UPDATE questions SET accepted_answer_id = ?, updated_at = ? WHERE id = ?', (answer_id, now, question_id))

        conn.commit()
        return True, None
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def get_tags():
    conn = get_conn()
    try:
        rows = conn.execute('SELECT tags FROM questions').fetchall()
        tag_count = {}
        for r in rows:
            tags = r['tags'].split(',')
            for t in tags:
                t = t.strip()
                if t:
                    tag_count[t] = tag_count.get(t, 0) + 1
        return sorted(tag_count.items(), key=lambda x: x[1], reverse=True)
    finally:
        conn.close()

def get_user_questions(user_id):
    conn = get_conn()
    try:
        rows = conn.execute('''
            SELECT q.*, u.username
            FROM questions q JOIN users u ON q.user_id = u.id
            WHERE q.user_id = ?
            ORDER BY q.created_at DESC
        ''', (user_id,)).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()

def get_user_answers(user_id):
    conn = get_conn()
    try:
        rows = conn.execute('''
            SELECT a.*, q.title, q.user_id as question_owner_id
            FROM answers a JOIN questions q ON a.question_id = q.id
            WHERE a.user_id = ?
            ORDER BY a.created_at DESC
        ''', (user_id,)).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()
