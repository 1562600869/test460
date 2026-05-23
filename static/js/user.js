const UserPage = {
    userId: null,
    user: null,
    questions: [],
    answers: [],
    activeTab: 'questions',

    init() {
        this.userId = parseInt(document.getElementById('userId').value);
        this.loadUser();
    },

    async loadUser() {
        const result = await apiRequest(`/api/user/${this.userId}`);
        if (!result.ok) {
            document.getElementById('userProfile').innerHTML =
                '<div class="empty-state"><h3>用户不存在</h3></div>';
            return;
        }

        this.user = result.data.user;
        this.questions = result.data.questions;
        this.answers = result.data.answers;

        this.renderProfile();
        this.renderContent();
    },

    renderProfile() {
        const u = this.user;
        const container = document.getElementById('userProfile');
        const initial = u.username.charAt(0).toUpperCase();

        container.innerHTML = `
        <div class="user-header">
            <div class="user-avatar">${escapeHtml(initial)}</div>
            <div>
                <div class="user-name">${escapeHtml(u.username)}</div>
                <div class="user-joined">加入于 ${u.created_at_str}</div>
            </div>
        </div>
        <div class="user-stats">
            <div class="user-stat">
                <div class="user-stat-num">${u.question_count}</div>
                <div class="user-stat-label">提问</div>
            </div>
            <div class="user-stat">
                <div class="user-stat-num">${u.answer_count}</div>
                <div class="user-stat-label">回答</div>
            </div>
            <div class="user-stat">
                <div class="user-stat-num">${u.total_votes}</div>
                <div class="user-stat-label">获得赞</div>
            </div>
        </div>
        `;
    },

    renderContent() {
        const container = document.getElementById('userContent');

        container.innerHTML = `
        <div class="user-tabs">
            <button class="user-tab ${this.activeTab === 'questions' ? 'active' : ''}"
                    onclick="UserPage.switchTab('questions')">
                提问 (${this.questions.length})
            </button>
            <button class="user-tab ${this.activeTab === 'answers' ? 'active' : ''}"
                    onclick="UserPage.switchTab('answers')">
                回答 (${this.answers.length})
            </button>
        </div>
        <div class="user-tab-content" id="userTabContent">
            ${this.activeTab === 'questions' ? this.renderQuestionsTab() : this.renderAnswersTab()}
        </div>
        `;
    },

    switchTab(tab) {
        this.activeTab = tab;
        this.renderContent();
    },

    renderQuestionsTab() {
        if (this.questions.length === 0) {
            return '<div class="empty-state"><h3>暂无提问</h3></div>';
        }

        return `
        <div class="user-questions-list">
            ${this.questions.map(q => {
                const votes = q.upvotes - q.downvotes;
                return `
                <div class="user-question-item">
                    <a href="/question/${q.id}" class="question-title">${escapeHtml(q.title)}</a>
                    <div class="tags">
                        ${q.tags_list.map(t => `<a href="/?tag=${encodeURIComponent(t)}" class="tag">${escapeHtml(t)}</a>`).join('')}
                    </div>
                    <div class="question-user" style="margin-top:8px;">
                        ${votes} 票 · ${q.answer_count} 回答 · ${q.created_at_str}
                    </div>
                </div>
                `;
            }).join('')}
        </div>
        `;
    },

    renderAnswersTab() {
        if (this.answers.length === 0) {
            return '<div class="empty-state"><h3>暂无回答</h3></div>';
        }

        return `
        <div class="user-answers-list">
            ${this.answers.map(a => {
                const votes = a.upvotes - a.downvotes;
                return `
                <div class="user-answer-item">
                    <div class="user-answer-meta">
                        <a href="/question/${a.question_id}">${escapeHtml(a.title)}</a>
                        · ${votes} 票 · ${a.is_accepted ? '<span style="color:#45a164;font-weight:600;">已采纳</span> · ' : ''}${a.created_at_str}
                    </div>
                    <div class="user-answer-excerpt">${truncateText(a.content.replace(/[#>*_`]/g, ''), 200)}</div>
                </div>
                `;
            }).join('')}
        </div>
        `;
    }
};
