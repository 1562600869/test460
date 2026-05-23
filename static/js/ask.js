const Ask = {
    init() {
        const content = document.getElementById('content');
        const preview = document.getElementById('previewContent');

        if (content && preview) {
            const updatePreview = () => {
                preview.innerHTML = Markdown.render(content.value);
            };
            content.addEventListener('input', updatePreview);
            updatePreview();
        }

        const form = document.getElementById('askForm');
        if (form) {
            form.addEventListener('submit', async (e) => {
                e.preventDefault();
                const title = document.getElementById('title').value.trim();
                const contentVal = document.getElementById('content').value.trim();
                const tags = document.getElementById('tags').value.trim();

                const result = await apiRequest('/api/questions', {
                    method: 'POST',
                    body: { title, content: contentVal, tags }
                });

                if (result.ok && result.data.success) {
                    window.location.href = `/question/${result.data.question_id}`;
                } else {
                    showError('errorMsg', result.data.error || '发布失败');
                }
            });
        }
    }
};
