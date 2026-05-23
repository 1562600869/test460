const Markdown = {
    render(text) {
        if (!text) return '';
        text = text.replace(/\r\n/g, '\n');
        let lines = text.split('\n');
        let html = '';
        let inCodeBlock = false;
        let codeLang = '';
        let codeBuffer = [];
        let inBlockquote = false;
        let blockquoteBuffer = [];

        let i = 0;
        while (i < lines.length) {
            let line = lines[i];

            if (line.trim().startsWith('```')) {
                if (!inCodeBlock) {
                    inCodeBlock = true;
                    codeLang = line.trim().slice(3).trim();
                    codeBuffer = [];
                } else {
                    html += '<pre><code' + (codeLang ? ` class="lang-${codeLang}"` : '') + '>' +
                        escapeHtml(codeBuffer.join('\n')) + '</code></pre>';
                    inCodeBlock = false;
                }
                i++;
                continue;
            }

            if (inCodeBlock) {
                codeBuffer.push(line);
                i++;
                continue;
            }

            if (line.trim().startsWith('>')) {
                if (!inBlockquote) {
                    inBlockquote = true;
                    blockquoteBuffer = [];
                }
                blockquoteBuffer.push(line.replace(/^>\s?/, ''));
                i++;
                continue;
            } else if (inBlockquote) {
                html += '<blockquote>' + this.renderInline(blockquoteBuffer.join(' ')) + '</blockquote>';
                inBlockquote = false;
            }

            if (line.trim() === '') {
                if (i > 0 && lines[i-1].trim() !== '') {
                    html += '\n';
                }
                i++;
                continue;
            }

            let headingMatch = line.match(/^(#{1,4})\s+(.+)$/);
            if (headingMatch) {
                let level = headingMatch[1].length;
                html += `<h${level}>${this.renderInline(headingMatch[2])}</h${level}>`;
                i++;
                continue;
            }

            if (line.match(/^\s*[-*+]\s+(.+)$/)) {
                html += '<ul>';
                while (i < lines.length && lines[i].match(/^\s*[-*+]\s+(.+)$/)) {
                    let itemMatch = lines[i].match(/^\s*[-*+]\s+(.+)$/);
                    html += '<li>' + this.renderInline(itemMatch[1]) + '</li>';
                    i++;
                }
                html += '</ul>';
                continue;
            }

            if (line.match(/^\s*\d+\.\s+(.+)$/)) {
                html += '<ol>';
                while (i < lines.length && lines[i].match(/^\s*\d+\.\s+(.+)$/)) {
                    let itemMatch = lines[i].match(/^\s*\d+\.\s+(.+)$/);
                    html += '<li>' + this.renderInline(itemMatch[1]) + '</li>';
                    i++;
                }
                html += '</ol>';
                continue;
            }

            let paraLines = [line];
            i++;
            while (i < lines.length &&
                   lines[i].trim() !== '' &&
                   !lines[i].match(/^#{1,4}\s+/) &&
                   !lines[i].match(/^\s*[-*+]\s+/) &&
                   !lines[i].match(/^\s*\d+\.\s+/) &&
                   !lines[i].trim().startsWith('>') &&
                   !lines[i].trim().startsWith('```')) {
                paraLines.push(lines[i]);
                i++;
            }
            html += '<p>' + this.renderInline(paraLines.join(' ')) + '</p>';
        }

        if (inCodeBlock) {
            html += '<pre><code>' + escapeHtml(codeBuffer.join('\n')) + '</code></pre>';
        }
        if (inBlockquote) {
            html += '<blockquote>' + this.renderInline(blockquoteBuffer.join(' ')) + '</blockquote>';
        }

        return html;
    },

    renderInline(text) {
        text = escapeHtml(text);
        text = text.replace(/\*\*\*(.+?)\*\*\*/g, '<strong><em>$1</em></strong>');
        text = text.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>');
        text = text.replace(/\*(.+?)\*/g, '<em>$1</em>');
        text = text.replace(/___(.+?)___/g, '<strong><em>$1</em></strong>');
        text = text.replace(/__(.+?)__/g, '<strong>$1</strong>');
        text = text.replace(/_(.+?)_/g, '<em>$1</em>');
        text = text.replace(/`([^`]+)`/g, '<code>$1</code>');
        text = text.replace(/\[([^\]]+)\]\(([^)]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>');
        return text;
    }
};
