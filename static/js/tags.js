const TagsPage = {
    tags: [],

    init() {
        this.loadTags();
    },

    async loadTags() {
        const result = await apiRequest('/api/tags');
        if (result.ok) {
            this.tags = result.data.tags;
            this.renderTags();
        } else {
            document.getElementById('tagsPage').innerHTML =
                '<div class="empty-state"><h3>加载失败</h3></div>';
        }
    },

    renderTags() {
        const container = document.getElementById('tagsPage');
        if (this.tags.length === 0) {
            container.innerHTML = '<div class="empty-state"><h3>暂无标签</h3><p>发布问题时添加标签</p></div>';
            return;
        }

        container.innerHTML = `
        <div class="tags-grid">
            ${this.tags.map(t => `
                <div class="tag-card">
                    <a href="/?tag=${encodeURIComponent(t.name)}" class="tag">${escapeHtml(t.name)}</a>
                    <div class="tag-count">${t.count} 个问题</div>
                </div>
            `).join('')}
        </div>
        `;
    }
};
