const QuestionDetail = {
    questionId: null,
    question: null,
    answers: [],
    currentUserId: 0,

    init() {
        this.questionId = parseInt(document.getElementById('questionId').value);
        this.loadQuestion();
    },

    async loadQuestion() {
        const result = await apiRequest(`/api/question/${this.questionId}`);
        if (!result.ok) {
            document.getElementById('questionDetail').innerHTML =
                '<div class="empty-state"><h3>问题不存在</h3><p>该问题可能已被删除</p></div>';
            return;
        }

        this.question = result.data.question;
        this.answers = result.data.answers;
        this.currentUserId = result.data.current_user_id || 0;

        this.renderQuestion();
        this.renderAnswers();
        this.renderAnswerForm();
    },

    renderQuestion() {
        const q = this.question;
        const votes = q.upvotes - q.downvotes;
        const container = document.getElementById('questionDetail');

        container.innerHTML = `
        <div class="question-header">
            <h1>${escapeHtml(q.title)}</h1>
            <div class="tags">
                ${q.tags_list.map(t => `<a href="/?tag=${encodeURIComponent(t)}" class="tag">${escapeHtml(t)}</a>`).join('')}
            </div>
        </div>
        <div class="question-body">
            <div class="vote-section">
                <button class="vote-btn upvote-btn ${q.user_vote === 1 ? 'upvoted' : ''}"
                        onclick="QuestionDetail.voteQuestion(1)"
                        ${!this.currentUserId || this.currentUserId === q.user_id ? 'disabled style="opacity:0.4"' : ''}>▲</button>
                <span class="vote-count" id="questionVotes">${votes}</span>
                <button class="vote-btn downvote-btn ${q.user_vote === -1 ? 'downvoted' : ''}"
                        onclick="QuestionDetail.voteQuestion(-1)"
                        ${!this.currentUserId || this.currentUserId === q.user_id ? 'disabled style="opacity:0.4"' : ''}>▼</button>
            </div>
            <div class="content-section">
                <div class="post-content">${Markdown.render(q.content)}</div>
                <div class="post-footer">
                    <div></div>
                    <div class="post-user">
                        提问于 ${q.created_at_str}<br>
                        <a href="/user/${q.user_id}" class="user-link">${escapeHtml(q.username)}</a>
                    </div>
                </div>
            </div>
        </div>
        `;
    },

    renderAnswers() {
        const container = document.getElementById('answersSection');
        const answers = this.answers;

        let headerHtml = `<div class="answers-header"><h2>${answers.length} 个回答</h2></div>`;
        if (answers.length === 0) {
            headerHtml += '<div class="empty-state"><h3>暂无回答</h3><p>成为第一个回答的人吧！</p></div>';
        }

        container.innerHTML = headerHtml + answers.map(a => this.renderAnswerItem(a)).join('');
    },

    renderAnswerItem(a) {
        const votes = a.upvotes - a.downvotes;
        const isQuestionOwner = this.currentUserId === this.question.user_id;
        const canAccept = isQuestionOwner && this.currentUserId !== a.user_id;

        return `
        <div class="answer-item ${a.is_accepted ? 'accepted' : ''}" id="answer-${a.id}">
            <div class="vote-section">
                ${canAccept || a.is_accepted ? `
                <button class="accept-btn ${a.is_accepted ? 'active' : ''}"
                        onclick="QuestionDetail.acceptAnswer(${a.id})"
                        title="${a.is_accepted ? '已采纳的回答' : '采纳此回答'}">
                    ${a.is_accepted ? '✓' : '○'}
                </button>
                ${a.is_accepted ? '<div class="accepted-badge">已采纳</div>' : ''}
                ` : ''}
                <button class="vote-btn upvote-btn ${a.user_vote === 1 ? 'upvoted' : ''}"
                        onclick="QuestionDetail.voteAnswer(${a.id}, 1)"
                        ${!this.currentUserId || this.currentUserId === a.user_id ? 'disabled style="opacity:0.4"' : ''}>▲</button>
                <span class="vote-count" id="answerVotes-${a.id}">${votes}</span>
                <button class="vote-btn downvote-btn ${a.user_vote === -1 ? 'downvoted' : ''}"
                        onclick="QuestionDetail.voteAnswer(${a.id}, -1)"
                        ${!this.currentUserId || this.currentUserId === a.user_id ? 'disabled style="opacity:0.4"' : ''}>▼</button>
            </div>
            <div class="content-section">
                <div class="post-content">${Markdown.render(a.content)}</div>
                <div class="post-footer">
                    <div></div>
                    <div class="post-user">
                        回答于 ${a.created_at_str}<br>
                        <a href="/user/${a.user_id}" class="user-link">${escapeHtml(a.username)}</a>
                    </div>
                </div>
            </div>
        </div>
        `;
    },

    renderAnswerForm() {
        const container = document.getElementById('answerFormSection');

        if (!this.currentUserId) {
            container.innerHTML = `
            <div class="login-prompt">
                请 <a href="/login">登录</a> 后发表回答
            </div>
            `;
            return;
        }

        container.innerHTML = `
        <h3>你的回答</h3>
        <form id="answerForm">
            <div class="form-group">
                <textarea id="answerContent" rows="8" placeholder="详细描述你的回答，支持 Markdown 格式" required minlength="5"></textarea>
                <small class="form-hint">至少5个字符，支持 Markdown 语法</small>
            </div>
            <div class="markdown-preview">
                <h3>预览</h3>
                <div class="preview-content" id="answerPreview"></div>
            </div>
            <div class="error" id="answerError"></div>
            <button type="submit" class="btn btn-primary">提交回答</button>
        </form>
        `;

        const content = document.getElementById('answerContent');
        const preview = document.getElementById('answerPreview');
        content.addEventListener('input', () => {
            preview.innerHTML = Markdown.render(content.value);
        });

        document.getElementById('answerForm').addEventListener('submit', async (e) => {
            e.preventDefault();
            const contentVal = content.value.trim();
            const result = await apiRequest(`/api/question/${this.questionId}/answer`, {
                method: 'POST',
                body: { content: contentVal }
            });
            if (result.ok && result.data.success) {
                this.loadQuestion();
            } else {
                showError('answerError', result.data.error || '提交失败');
            }
        });
    },

    async voteQuestion(voteType) {
        if (!this.currentUserId) return;
        const result = await apiRequest(`/api/vote/question/${this.questionId}`, {
            method: 'POST',
            body: { vote_type: voteType }
        });
        if (result.ok && result.data.success) {
            const votes = result.data.votes.upvotes - result.data.votes.downvotes;
            document.getElementById('questionVotes').textContent = votes;
            const upBtn = document.querySelector('.vote-btn.upvote-btn');
            const downBtn = document.querySelector('.vote-btn.downvote-btn');
            upBtn.classList.toggle('upvoted', voteType === 1 && !upBtn.classList.contains('upvoted'));
            downBtn.classList.toggle('downvoted', voteType === -1 && !downBtn.classList.contains('downvoted'));
            if (voteType === 1) downBtn.classList.remove('downvoted');
            if (voteType === -1) upBtn.classList.remove('upvoted');
        } else {
            alert(result.data.error || '投票失败');
        }
    },

    async voteAnswer(answerId, voteType) {
        if (!this.currentUserId) return;
        const result = await apiRequest(`/api/vote/answer/${answerId}`, {
            method: 'POST',
            body: { vote_type: voteType }
        });
        if (result.ok && result.data.success) {
            const votes = result.data.votes.upvotes - result.data.votes.downvotes;
            document.getElementById(`answerVotes-${answerId}`).textContent = votes;
            const answerEl = document.getElementById(`answer-${answerId}`);
            const upBtn = answerEl.querySelector('.upvote-btn');
            const downBtn = answerEl.querySelector('.downvote-btn');
            upBtn.classList.toggle('upvoted', voteType === 1 && !upBtn.classList.contains('upvoted'));
            downBtn.classList.toggle('downvoted', voteType === -1 && !downBtn.classList.contains('downvoted'));
            if (voteType === 1) downBtn.classList.remove('downvoted');
            if (voteType === -1) upBtn.classList.remove('upvoted');
        } else {
            alert(result.data.error || '投票失败');
        }
    },

    async acceptAnswer(answerId) {
        if (!this.currentUserId) return;
        const result = await apiRequest(`/api/accept/${answerId}`, {
            method: 'POST',
            body: {}
        });
        if (result.ok && result.data.success) {
            this.loadQuestion();
        } else {
            alert(result.data.error || '操作失败');
        }
    }
};
