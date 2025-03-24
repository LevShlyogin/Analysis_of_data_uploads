document.addEventListener('DOMContentLoaded', function() {
    // Переключение темы
    const themeSwitcher = document.getElementById('theme-switcher');
    const themeIcon = themeSwitcher.querySelector('i');

    // Проверка сохраненной темы
    const savedTheme = localStorage.getItem('theme') || 'light';
    if (savedTheme === 'dark') {
        document.documentElement.setAttribute('data-theme', 'dark');
        themeIcon.classList.remove('bi-moon-fill');
        themeIcon.classList.add('bi-sun-fill');
    }

    themeSwitcher.addEventListener('click', function() {
        const currentTheme = document.documentElement.getAttribute('data-theme') || 'light';

        if (currentTheme === 'light') {
            document.documentElement.setAttribute('data-theme', 'dark');
            themeIcon.classList.remove('bi-moon-fill');
            themeIcon.classList.add('bi-sun-fill');
            localStorage.setItem('theme', 'dark');
        } else {
            document.documentElement.setAttribute('data-theme', 'light');
            themeIcon.classList.remove('bi-sun-fill');
            themeIcon.classList.add('bi-moon-fill');
            localStorage.setItem('theme', 'light');
        }
    });

    // Функционал загрузки файлов
    if (document.getElementById('upload-form')) {
        setupFileUpload();
        setupFormValidation();
    }
});

function setupFileUpload() {
    const fileInput = document.getElementById('file-input');
    const fileSelectBtn = document.getElementById('file-select-btn');
    const uploadArea = document.querySelector('.upload-area');
    const fileList = document.getElementById('file-list');
    const submitBtn = document.getElementById('submit-btn');
    const resetBtn = document.getElementById('reset-btn');

    // Открытие диалога выбора файлов
    fileSelectBtn.addEventListener('click', function() {
        fileInput.click();
    });

    uploadArea.addEventListener('click', function() {
        fileInput.click();
    });

    // Обработка выбранных файлов
    fileInput.addEventListener('change', function() {
        handleFiles(this.files);
    });

    // Drag and drop
    ['dragenter', 'dragover', 'dragleave', 'drop'].forEach(eventName => {
        uploadArea.addEventListener(eventName, preventDefaults, false);
    });

    function preventDefaults(e) {
        e.preventDefault();
        e.stopPropagation();
    }

    ['dragenter', 'dragover'].forEach(eventName => {
        uploadArea.addEventListener(eventName, highlight, false);
    });

    ['dragleave', 'drop'].forEach(eventName => {
        uploadArea.addEventListener(eventName, unhighlight, false);
    });

    function highlight() {
        uploadArea.classList.add('dragover');
    }

    function unhighlight() {
        uploadArea.classList.remove('dragover');
    }

    uploadArea.addEventListener('drop', function(e) {
        const dt = e.dataTransfer;
        const files = dt.files;

        handleFiles(files);
    });

    // Обработка файлов
    function handleFiles(files) {
        if (files.length > 0) {
            fileList.innerHTML = '';
            fileList.classList.remove('d-none');

            Array.from(files).forEach(file => {
                const item = document.createElement('div');
                item.className = 'list-group-item file-item';

                const icon = document.createElement('i');
                icon.className = 'bi bi-file-earmark';

                const fileName = document.createElement('span');
                fileName.className = 'file-name';
                fileName.textContent = file.name;

                const size = document.createElement('small');
                size.className = 'text-muted ms-2';
                size.textContent = formatFileSize(file.size);

                item.appendChild(icon);
                item.appendChild(fileName);
                item.appendChild(size);

                fileList.appendChild(item);
            });

            // Активируем кнопку отправки формы
            submitBtn.disabled = false;
        }
    }

    // Форматирование размера файла
    function formatFileSize(bytes) {
        if (bytes === 0) return '0 Bytes';

        const k = 1024;
        const sizes = ['Bytes', 'KB', 'MB', 'GB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));

        return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
    }

    // Сброс формы
    resetBtn.addEventListener('click', function() {
        document.getElementById('upload-form').reset();
        fileList.innerHTML = '';
        fileList.classList.add('d-none');
        submitBtn.disabled = true;
    });

    // Отправка формы с прогресс-баром (симуляция)
    document.getElementById('upload-form').addEventListener('submit', function(e) {
        const progressContainer = document.getElementById('progress-container');
        const progressBar = document.getElementById('progress-bar');
        const processingStatus = document.getElementById('processing-status');

        // Не показываем симуляцию загрузки, если форма не валидна
        if (!this.checkValidity()) {
            return;
        }

        // Показываем прогресс
        progressContainer.classList.remove('d-none');
        processingStatus.classList.remove('d-none');
        processingStatus.textContent = 'Обработка файлов...';
        processingStatus.className = 'alert mt-4 alert-info';

        // Блокируем кнопки
        submitBtn.disabled = true;
        resetBtn.disabled = true;

        // Симуляция прогресса загрузки
        let progress = 0;
        const interval = setInterval(function() {
            progress += 5;
            progressBar.style.width = progress + '%';
            progressBar.setAttribute('aria-valuenow', progress);

            if (progress >= 100) {
                clearInterval(interval);
                // Здесь форма уже отправлена, но мы могли бы обновить статус
                // processingStatus.textContent = 'Файлы успешно обработаны!';
                // processingStatus.className = 'alert mt-4 alert-success';
            }
        }, 200);
    });
}

function setupFormValidation() {
    'use strict';

    // Fetch all the forms we want to apply custom Bootstrap validation styles to
    const forms = document.querySelectorAll('.needs-validation');

    // Loop over them and prevent submission
    Array.from(forms).forEach(form => {
        form.addEventListener('submit', event => {
            if (!form.checkValidity()) {
                event.preventDefault();
                event.stopPropagation();
            }

            form.classList.add('was-validated');
        }, false);
    });
}