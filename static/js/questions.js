const Questions = {
    currentSort: 'newest',
    currentTag: null,

    init() {
        const urlParams = new URLSearchParams(window.location.search);
        this.currentTag = urlParams.get('tag');
        if (this.currentTag) {
            document.querySelector('.page-header h1').textContent = `标签: ${this.currentTag}`;
        }

        document.querySelectorAll('.sort-btn').forEach(btn => {
            btn.addEventListener('click', () => {
                document.querySelectorAll('.sort-btn').forEach(b => b.classList.remove('active'));
                btn.classList.add('active');
                this.currentSort = btn.dataset.sort;
                this.loadQuestions();
            });
        });

        this.loadQuestions();
    },

    async loadQuestions() {
        const list = document.getElementById('questionsList');
        list.innerHTML = '<div class="loading">加载中...</div>';

        let url = `/api/questions?sort=${this.currentSort}`;
        if (this.currentTag) {
            url += `&tag=${encodeURIComponent(this.currentTag)}`;
        }

        const result = await apiRequest(url);
        if (result.ok) {
            this.renderQuestions(result.data.questions);
        } else {
            list.innerHTML = '<div class="empty-state"><h3>加载失败</h3><p>请稍后重试</p></div>';
        }
    },

    renderQuestions(questions) {
        const list = document.getElementById('questionsList');
        if (!questions || questions.length === 0) {
            list.innerHTML = '<div class="empty-state"><h3>暂无问题</h3><p>成为第一个提问的人吧！</p></div>';
            return;
        }

        list.innerHTML = questions.map(q => this.renderQuestionItem(q)).join('');
    },

    renderQuestionItem(q) {
        const votes = q.upvotes - q.downvotes;
        const hasAnswers = q.answer_count > 0;
        const isAnswered = q.accepted_answer_id;

        return `
        <div class="question-item">
            <div class="question-stats">
                <div class="stat-item">
                    <span class="stat-num">${votes}</span>
                    <span class="stat-label">投票</span>
                </div>
                <div class="stat-item ${hasAnswers ? 'has-answers' : ''}">
                    <span class="stat-num">${q.answer_count}</span>
                    <span class="stat-label">回答</span>
                </div>
            </div>
            <div class="question-summary">
                <a href="/question/${q.id}" class="question-title">${escapeHtml(q.title)}</a>
                <div class="question-excerpt">${this.getExcerpt(q.content)}</div>
                <div class="question-meta">
                    <div class="tags">
                        ${q.tags_list.map(t => `<a href="/?tag=${encodeURIComponent(t)}" class="tag">${escapeHtml(t)}</a>`).join('')}
                    </div>
                    <div class="question-user">
                        ${q.created_at_str} ·
                        <a href="/user/${q.user_id}" class="user-link">${escapeHtml(q.username)}</a>
                    </div>
                </div>
            </div>
        </div>
        `;
    },

    getExcerpt(content) {
        content = content.replace(/```[\s\S]*?```/g, '[代码]');
        content = content.replace(/`[^`]+`/g, '[代码]');
        content = content.replace(/[#>*_]/g, '');
        return truncateText(content, 150);
    }
};
