// ===== DOM Elements =====
const uploadZone = document.getElementById('uploadZone');
const fileInput = document.getElementById('fileInput');
const uploadProgress = document.getElementById('uploadProgress');
const progressFill = document.getElementById('progressFill');
const progressText = document.getElementById('progressText');
const resultSection = document.getElementById('resultSection');
const previewImg = document.getElementById('previewImg');
const shortUrlInput = document.getElementById('shortUrl');
const markdownUrlInput = document.getElementById('markdownUrl');
const htmlUrlInput = document.getElementById('htmlUrl');
const imageGrid = document.getElementById('imageGrid');
const refreshBtn = document.getElementById('refreshBtn');
const toast = document.getElementById('toast');

// ===== Event Listeners =====

// Click to upload
uploadZone.addEventListener('click', () => fileInput.click());

// File input change
fileInput.addEventListener('change', (e) => {
    const files = Array.from(e.target.files);
    if (files.length > 0) {
        uploadFiles(files);
    }
});

// Drag and drop
uploadZone.addEventListener('dragover', (e) => {
    e.preventDefault();
    uploadZone.classList.add('drag-over');
});

uploadZone.addEventListener('dragleave', (e) => {
    e.preventDefault();
    uploadZone.classList.remove('drag-over');
});

uploadZone.addEventListener('drop', (e) => {
    e.preventDefault();
    uploadZone.classList.remove('drag-over');
    const files = Array.from(e.dataTransfer.files).filter(f => f.type.startsWith('image/'));
    if (files.length > 0) {
        uploadFiles(files);
    }
});

// Paste support
document.addEventListener('paste', (e) => {
    const items = Array.from(e.clipboardData.items);
    const imageFiles = items
        .filter(item => item.type.startsWith('image/'))
        .map(item => item.getAsFile())
        .filter(Boolean);

    if (imageFiles.length > 0) {
        uploadFiles(imageFiles);
    }
});

// Copy buttons
document.querySelectorAll('.copy-btn').forEach(btn => {
    btn.addEventListener('click', () => {
        const targetId = btn.dataset.target;
        const input = document.getElementById(targetId);
        copyToClipboard(input.value);
    });
});

// Refresh button
refreshBtn.addEventListener('click', loadImages);

// ===== Functions =====

async function uploadFiles(files) {
    for (const file of files) {
        await uploadFile(file);
    }
}

async function uploadFile(file) {
    const formData = new FormData();
    formData.append('file', file);

    // Show progress
    uploadProgress.style.display = 'block';
    progressFill.style.width = '0%';
    progressText.textContent = `上傳中: ${file.name}`;

    try {
        // Simulate progress (since fetch doesn't support progress for small files easily)
        let progress = 0;
        const progressInterval = setInterval(() => {
            progress += Math.random() * 20;
            if (progress > 90) progress = 90;
            progressFill.style.width = progress + '%';
        }, 100);

        const response = await fetch('/upload', {
            method: 'POST',
            body: formData
        });

        clearInterval(progressInterval);
        progressFill.style.width = '100%';

        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.error || '上傳失敗');
        }

        const result = await response.json();

        // Show result
        progressText.textContent = '上傳完成！';
        setTimeout(() => {
            uploadProgress.style.display = 'none';
        }, 1000);

        // Display result
        showResult(result);

        // Refresh image list
        loadImages();

        showToast('上傳成功！', 'success');

    } catch (error) {
        progressText.textContent = `錯誤: ${error.message}`;
        progressFill.style.width = '0%';
        showToast(error.message, 'error');
    }

    // Reset file input
    fileInput.value = '';
}

function showResult(result) {
    resultSection.style.display = 'block';
    previewImg.src = result.short_url;
    shortUrlInput.value = result.short_url;
    markdownUrlInput.value = result.markdown;
    htmlUrlInput.value = result.html;

    // Scroll to result
    resultSection.scrollIntoView({ behavior: 'smooth', block: 'center' });
}

async function loadImages() {
    imageGrid.innerHTML = '<div class="loading-placeholder">載入中...</div>';

    try {
        const response = await fetch('/list');
        const data = await response.json();

        if (data.images.length === 0) {
            imageGrid.innerHTML = '<div class="empty-placeholder">還沒有上傳任何圖片</div>';
            return;
        }

        imageGrid.innerHTML = data.images.map(img => `
            <div class="image-card" data-code="${img.short_code}" data-url="${img.short_url}">
                <div class="image-card-preview">
                    <img src="${img.short_url}" alt="${img.original_name}" loading="lazy">
                </div>
                <div class="image-card-actions">
                    <button class="btn-copy" onclick="copyImageUrl('${img.short_url}')">複製連結</button>
                    <button class="btn-delete" onclick="deleteImage('${img.short_code}')">刪除</button>
                </div>
                <div class="image-card-info">
                    <div class="image-card-name" title="${img.original_name}">${img.original_name}</div>
                </div>
            </div>
        `).join('');

    } catch (error) {
        imageGrid.innerHTML = '<div class="empty-placeholder">載入失敗，請重試</div>';
    }
}

async function deleteImage(shortCode) {
    if (!confirm('確定要刪除這張圖片嗎？')) return;

    try {
        const response = await fetch(`/delete/${shortCode}`, {
            method: 'DELETE'
        });

        if (!response.ok) {
            throw new Error('刪除失敗');
        }

        showToast('已刪除', 'success');
        loadImages();

    } catch (error) {
        showToast(error.message, 'error');
    }
}

function copyImageUrl(url) {
    copyToClipboard(url);
}

function copyToClipboard(text) {
    navigator.clipboard.writeText(text).then(() => {
        showToast('已複製到剪貼簿', 'success');
    }).catch(() => {
        // Fallback
        const textarea = document.createElement('textarea');
        textarea.value = text;
        document.body.appendChild(textarea);
        textarea.select();
        document.execCommand('copy');
        document.body.removeChild(textarea);
        showToast('已複製到剪貼簿', 'success');
    });
}

function showToast(message, type = 'success') {
    toast.textContent = message;
    toast.className = 'toast ' + type;
    toast.classList.add('show');

    setTimeout(() => {
        toast.classList.remove('show');
    }, 3000);
}

// ===== Init =====
loadImages();
