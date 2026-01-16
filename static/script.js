// Проверка загрузки скрипта
console.log('=== script.js загружен ===');

// Глобальные переменные
let currentData = null;
let currentCharts = [];
let displayedRows = 100;
let currentFileId = null;

// Загрузка файла по имени (определяем раньше, чтобы была доступна)
async function loadFileByName(filename) {
    try {
        console.log('Загрузка файла:', filename);
        console.log('Проверка функций:', {
            showLoading: typeof showLoading,
            hideError: typeof hideError
        });
        
        if (typeof showLoading === 'function') {
            showLoading();
        }
        if (typeof hideError === 'function') {
            hideError();
        }
        
        const url = `/load_file/${encodeURIComponent(filename)}`;
        console.log('URL запроса:', url);
        
        const response = await fetch(url);
        console.log('Ответ получен, статус:', response.status);
        
        const data = await response.json();
        console.log('Данные получены:', data);
        
        if (!response.ok) {
            throw new Error(data.error || 'Ошибка при загрузке файла');
        }
        
        currentData = data;
        currentFileId = data.file_id;
        displayedRows = 100;
        
        if (typeof displayResults === 'function') {
            displayResults(data);
        } else {
            console.error('Функция displayResults не определена!');
        }
        
        if (typeof hideLoading === 'function') {
            hideLoading();
        }
        
    } catch (error) {
        if (typeof hideLoading === 'function') {
            hideLoading();
        }
        if (typeof showError === 'function') {
            showError(error.message);
        }
        console.error('Ошибка при загрузке файла:', error);
    }
}

// Инициализация при загрузке страницы
document.addEventListener('DOMContentLoaded', function() {
    console.log('DOM загружен');
    
    // Инициализируем кнопки переключения моделей
    initModelSelector();
    
    // Проверяем параметр file в URL для автоматической загрузки
    const urlParams = new URLSearchParams(window.location.search);
    const fileParam = urlParams.get('file');
    console.log('Параметр file из URL:', fileParam);
    console.log('Полный URL:', window.location.href);
    
    if (fileParam) {
        console.log('Автоматическая загрузка файла:', fileParam);
        // Небольшая задержка, чтобы убедиться, что все элементы загружены
        setTimeout(function() {
            console.log('Вызываем loadFileByName');
            if (typeof loadFileByName === 'function') {
                loadFileByName(fileParam);
            } else {
                console.error('Функция loadFileByName не определена!');
            }
        }, 100);
    }
    
    const uploadForm = document.getElementById('uploadForm');
    const fileInput = document.getElementById('fileInput');
    const fileLabel = document.querySelector('.file-text');

    // Обновление текста при выборе файла
    fileInput.addEventListener('change', function(e) {
        if (e.target.files.length > 0) {
            fileLabel.textContent = e.target.files[0].name;
        } else {
            fileLabel.textContent = 'Выберите файл';
        }
    });

    // Обработка отправки формы
    uploadForm.addEventListener('submit', async function(e) {
        e.preventDefault();
        
        const file = fileInput.files[0];
        if (!file) {
            showError('Пожалуйста, выберите файл');
            return;
        }

        const formData = new FormData();
        formData.append('file', file);

        try {
            showLoading();
            hideError();

            const response = await fetch('/upload', {
                method: 'POST',
                body: formData
            });

            const data = await response.json();

            if (!response.ok) {
                throw new Error(data.error || 'Ошибка при загрузке файла');
            }

            currentData = data;
            currentFileId = data.file_id;
            displayedRows = 100;
            displayResults(data);
            hideLoading();

        } catch (error) {
            hideLoading();
            showError(error.message);
            console.error('Ошибка:', error);
        }
    });

    // Кнопка "Показать ещё"
    const loadMoreBtn = document.getElementById('loadMoreBtn');
    loadMoreBtn.addEventListener('click', async function() {
        if (currentData && currentFileId) {
            try {
                loadMoreBtn.disabled = true;
                loadMoreBtn.textContent = 'Загрузка...';
                
                const response = await fetch('/get_more_rows', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                    },
                    body: JSON.stringify({
                        file_id: currentFileId,
                        start_row: displayedRows,
                        count: 100
                    })
                });
                
                const data = await response.json();
                
                if (!response.ok) {
                    throw new Error(data.error || 'Ошибка при загрузке данных');
                }
                
                // Добавляем новые данные к существующим
                currentData.data = currentData.data.concat(data.data);
                displayedRows = data.end_row;
                displayTable(currentData, displayedRows);
                
                loadMoreBtn.disabled = false;
                loadMoreBtn.textContent = 'Показать ещё 100 строк';
                
            } catch (error) {
                loadMoreBtn.disabled = false;
                loadMoreBtn.textContent = 'Показать ещё 100 строк';
                showError(error.message);
                console.error('Ошибка:', error);
            }
        }
    });
});

// Отображение результатов
function displayResults(data) {
    const resultsSection = document.getElementById('resultsSection');
    resultsSection.classList.remove('hidden');

    // Отображаем таблицу
    displayTable(data, displayedRows);

    // Отображаем аналитику
    displayAnalytics(data.statistics);

    // Отображаем диаграммы
    displayCharts(data);

    // Запускаем анализ через Яндекс.GPT
    analyzeWithAI(data.data);

    // Показываем кнопку скачивания PDF после завершения анализа
    showDownloadButton();

    // Прокрутка к результатам
    resultsSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

// Отображение таблицы
function displayTable(data, maxRows) {
    const tableHead = document.getElementById('tableHead');
    const tableBody = document.getElementById('tableBody');
    const rowsInfo = document.getElementById('rowsInfo');
    const loadMoreBtn = document.getElementById('loadMoreBtn');

    // Очищаем таблицу
    tableHead.innerHTML = '';
    tableBody.innerHTML = '';

    // Создаем заголовки
    const headerRow = document.createElement('tr');
    data.columns.forEach(column => {
        const th = document.createElement('th');
        th.textContent = column;
        headerRow.appendChild(th);
    });
    tableHead.appendChild(headerRow);

    // Отображаем данные
    const rowsToShow = Math.min(maxRows, data.data.length);
    for (let i = 0; i < rowsToShow; i++) {
        const row = document.createElement('tr');
        data.columns.forEach(column => {
            const td = document.createElement('td');
            let value = data.data[i][column];
            
            // Форматируем значение
            if (value === null || value === undefined) {
                td.textContent = '';
                td.style.color = '#94a3b8';
                td.textContent = '—';
            } else if (typeof value === 'number') {
                td.textContent = formatNumber(value);
            } else if (typeof value === 'string' && value.match(/^\d{4}-\d{2}-\d{2}/)) {
                // Форматируем дату
                const date = new Date(value);
                td.textContent = date.toLocaleDateString('ru-RU');
            } else {
                td.textContent = String(value);
            }
            
            row.appendChild(td);
        });
        tableBody.appendChild(row);
    }

    // Обновляем информацию о строках
    rowsInfo.textContent = `Показано ${rowsToShow} из ${data.total_rows} строк`;
    
    // Показываем/скрываем кнопку "Показать ещё"
    if (rowsToShow < data.total_rows) {
        loadMoreBtn.classList.remove('hidden');
    } else {
        loadMoreBtn.classList.add('hidden');
    }
}

// Отображение аналитики
function displayAnalytics(statistics) {
    const analyticsContent = document.getElementById('analyticsContent');
    analyticsContent.innerHTML = '';

    Object.keys(statistics).forEach(column => {
        const stats = statistics[column];
        const card = document.createElement('div');
        card.className = 'analytics-card';

        const title = document.createElement('h3');
        title.textContent = column;
        card.appendChild(title);

        // Тип данных
        const typeItem = createStatItem('Тип данных', stats.type);
        card.appendChild(typeItem);

        // Количество уникальных значений
        const uniqueItem = createStatItem('Уникальных значений', formatNumber(stats.unique_count));
        card.appendChild(uniqueItem);

        // Количество пустых значений
        if (stats.null_count > 0) {
            const nullItem = createStatItem('Пустых значений', formatNumber(stats.null_count));
            card.appendChild(nullItem);
        }

        // Для числовых столбцов
        if (stats.type === 'numeric') {
            if (stats.sum !== undefined) {
                const sumItem = createStatItem('Сумма', formatNumber(stats.sum));
                card.appendChild(sumItem);
            }
            if (stats.mean !== undefined) {
                const meanItem = createStatItem('Среднее', formatNumber(stats.mean, 2));
                card.appendChild(meanItem);
            }
            if (stats.min !== undefined && stats.max !== undefined) {
                const rangeItem = createStatItem('Диапазон', `${formatNumber(stats.min)} - ${formatNumber(stats.max)}`);
                card.appendChild(rangeItem);
            }
        }

        analyticsContent.appendChild(card);
    });
}

// Создание элемента статистики
function createStatItem(label, value) {
    const item = document.createElement('div');
    item.className = 'stat-item';
    
    const labelSpan = document.createElement('span');
    labelSpan.className = 'stat-label';
    labelSpan.textContent = label;
    
    const valueSpan = document.createElement('span');
    valueSpan.className = 'stat-value';
    valueSpan.textContent = value;
    
    item.appendChild(labelSpan);
    item.appendChild(valueSpan);
    
    return item;
}

// Отображение диаграмм
function displayCharts(data) {
    const chartsContainer = document.getElementById('chartsContainer');
    chartsContainer.innerHTML = '';

    // Уничтожаем предыдущие диаграммы
    currentCharts.forEach(chart => chart.destroy());
    currentCharts = [];

    if (!data.suggested_charts || data.suggested_charts.length === 0) {
        chartsContainer.innerHTML = '<p style="text-align: center; color: #64748b; font-style: italic;">Не удалось определить подходящие данные для визуализации</p>';
        return;
    }

    data.suggested_charts.forEach((chartConfig, index) => {
        const chartCard = document.createElement('div');
        chartCard.className = 'chart-card';

        const title = document.createElement('h3');
        title.textContent = chartConfig.title;
        chartCard.appendChild(title);

        // Фильтр по годам (если есть столбец с годами)
        if (chartConfig.year_column) {
            const yearFilter = document.createElement('div');
            yearFilter.className = 'chart-type-selector';
            yearFilter.style.marginBottom = '15px';
            
            const yearLabel = document.createElement('label');
            yearLabel.textContent = 'Год: ';
            yearLabel.style.marginRight = '10px';
            yearLabel.style.fontFamily = "'Georgia', 'Times New Roman', serif";
            yearLabel.style.color = '#1e3a8a';
            
            const yearSelect = document.createElement('select');
            yearSelect.id = `yearFilter${index}`;
            yearSelect.style.padding = '8px 15px';
            yearSelect.style.border = '1px solid #e2e8f0';
            yearSelect.style.borderRadius = '6px';
            yearSelect.style.fontFamily = "'Georgia', 'Times New Roman', serif";
            yearSelect.style.fontSize = '0.95em';
            yearSelect.style.color = '#1e3a8a';
            yearSelect.style.backgroundColor = 'white';
            yearSelect.style.cursor = 'pointer';
            
            // Добавляем опцию "Все годы"
            const allYearsOption = document.createElement('option');
            allYearsOption.value = 'all';
            allYearsOption.textContent = 'Все годы';
            allYearsOption.selected = true;
            yearSelect.appendChild(allYearsOption);
            
            // Получаем уникальные годы из данных
            const years = new Set();
            const dataToUse = data.all_data || data.data;
            dataToUse.forEach(row => {
                if (row[chartConfig.year_column] !== null && row[chartConfig.year_column] !== undefined) {
                    years.add(row[chartConfig.year_column]);
                }
            });
            
            // Сортируем годы и добавляем в селектор
            Array.from(years).sort((a, b) => b - a).forEach(year => {
                const option = document.createElement('option');
                option.value = year;
                option.textContent = year;
                yearSelect.appendChild(option);
            });
            
            yearFilter.appendChild(yearLabel);
            yearFilter.appendChild(yearSelect);
            chartCard.appendChild(yearFilter);
            
            // Обработчик изменения года
            yearSelect.addEventListener('change', function() {
                const selectedYear = this.value;
                const chartData = data.all_data ? { ...data, all_data: data.all_data } : data;
                // Уничтожаем старую диаграмму
                if (currentCharts[index]) {
                    currentCharts[index].destroy();
                }
                // Создаем новую с фильтром по году
                createChart(canvas, { ...chartConfig, selectedYear: selectedYear }, chartData, index);
            });
        }

        // Контейнер для диаграммы
        const chartWrapper = document.createElement('div');
        chartWrapper.className = 'chart-wrapper';
        const canvas = document.createElement('canvas');
        canvas.id = `chart${index}`;
        chartWrapper.appendChild(canvas);
        chartCard.appendChild(chartWrapper);

        chartsContainer.appendChild(chartCard);

        // Загружаем все данные для диаграммы, если нужно
        if (currentFileId && !data.all_data) {
            loadAllDataForCharts(data, chartConfig, canvas, index);
        } else {
            // Создаем диаграмму с текущими данными
            createChart(canvas, chartConfig, data, index);
        }

    });
}

// Создание диаграммы
function createChart(canvas, config, data, index) {
    const ctx = canvas.getContext('2d');
    
    // Группируем данные по категории (столбчатая диаграмма)
    // Используем все данные, если доступны через API
    let dataToUse = data.all_data || data.data;
    
    // Применяем фильтр по году, если указан
    if (config.selectedYear && config.selectedYear !== 'all' && config.year_column) {
        dataToUse = dataToUse.filter(row => {
            return row[config.year_column] == config.selectedYear;
        });
    }
    
    const grouped = {};
    
    if (config.use_index) {
        // Используем индекс строки как категорию
        dataToUse.forEach((row, idx) => {
            const category = `Запись ${idx + 1}`;
            const value = parseFloat(row[config.value]) || 0;
            grouped[category] = value;
        });
    } else {
        // Группируем по указанной категории
        dataToUse.forEach(row => {
            const category = row[config.category] || 'Не указано';
            const value = parseFloat(row[config.value]) || 0;
            if (!grouped[category]) {
                grouped[category] = 0;
            }
            grouped[category] += value;
        });
    }

    // Преобразуем в массив и сортируем по значению (по убыванию)
    const entries = Object.entries(grouped).map(([label, value]) => ({
        label: label,
        value: value
    }));
    
    // Сортируем по значению (по убыванию)
    entries.sort((a, b) => b.value - a.value);
    
    // Ограничиваем количество, если указан top_limit
    if (config.top_limit && entries.length > config.top_limit) {
        entries.splice(config.top_limit);
    }
    
    const chartLabels = entries.map(e => e.label);
    const chartData = entries.map(e => e.value);

    // Всегда используем столбчатую диаграмму
    const chart = new Chart(ctx, {
        type: 'bar',
        data: {
            labels: chartLabels,
            datasets: [{
                label: config.value || 'Значение',
                data: chartData,
                backgroundColor: 'rgba(59, 130, 246, 0.6)',
                borderColor: 'rgba(30, 58, 138, 1)',
                borderWidth: 2
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    display: true,
                    position: 'top'
                },
                tooltip: {
                    callbacks: {
                        label: function(context) {
                            return `${context.dataset.label}: ${formatNumber(context.parsed.y, 1)}`;
                        }
                    }
                }
            },
            scales: {
                y: {
                    beginAtZero: true,
                    ticks: {
                        callback: function(value) {
                            return formatNumber(value, 1);
                        }
                    }
                },
                x: {
                    ticks: {
                        maxRotation: 45,
                        minRotation: 45,
                        autoSkip: false,
                        callback: function(value, index) {
                            const label = chartLabels[index];
                            // Обрезаем длинные названия
                            return label && label.length > 15 ? label.substring(0, 15) + '...' : label;
                        }
                    }
                }
            }
        }
    });

    // Сохраняем ссылку на диаграмму
    currentCharts[index] = chart;
}

// Генерация цветов для pie chart
function generateColors(count) {
    const colors = [];
    const baseColors = [
        'rgba(59, 130, 246, 0.6)',
        'rgba(16, 185, 129, 0.6)',
        'rgba(245, 158, 11, 0.6)',
        'rgba(239, 68, 68, 0.6)',
        'rgba(139, 92, 246, 0.6)',
        'rgba(236, 72, 153, 0.6)',
        'rgba(14, 165, 233, 0.6)',
        'rgba(34, 197, 94, 0.6)'
    ];
    
    for (let i = 0; i < count; i++) {
        colors.push(baseColors[i % baseColors.length]);
    }
    
    return colors;
}

// Получение названия типа диаграммы
function getChartTypeName(type) {
    const names = {
        'bar': 'Столбчатая',
        'line': 'Линейная',
        'pie': 'Круговая'
    };
    return names[type] || type;
}

// Форматирование чисел
function formatNumber(num, decimals = 0) {
    if (num === null || num === undefined || isNaN(num)) {
        return '—';
    }
    return new Intl.NumberFormat('ru-RU', {
        minimumFractionDigits: decimals,
        maximumFractionDigits: decimals
    }).format(num);
}

// Глобальная переменная для хранения текущей модели
let currentAIModel = 'yandexgpt';
let currentTableRows = null;

// Анализ данных через Яндекс.GPT
async function analyzeWithAI(tableRows, model = null) {
    const aiSection = document.querySelector('.ai-section');
    const aiPlaceholder = aiSection ? aiSection.querySelector('.ai-placeholder') : null;
    
    if (!aiPlaceholder) {
        console.error('Элемент .ai-placeholder не найден');
        return;
    }
    
    // Сохраняем данные таблицы для повторного анализа
    currentTableRows = tableRows;
    
    // Используем переданную модель или текущую выбранную
    const modelToUse = model || currentAIModel;
    
    // Показываем индикатор загрузки
    const modelName = modelToUse === 'yandexgpt-lite' ? 'GPT Mini' : 'YandexGPT';
    aiPlaceholder.innerHTML = `<p>⏳ Анализ данных через ${modelName}...</p>`;
    
    try {
        // Берем первые 15 строк
        const rowsToAnalyze = tableRows.slice(0, 15);
        
        const response = await fetch('/analyze_with_ai', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                table_rows: rowsToAnalyze,
                model: modelToUse
            })
        });
        
        const result = await response.json();
        
        if (!response.ok) {
            throw new Error(result.error || 'Ошибка при анализе данных');
        }
        
        if (result.success && result.analysis) {
            // Отображаем результат анализа
            aiPlaceholder.innerHTML = `
                <div class="ai-analysis-content">
                    <p>${result.analysis.replace(/\n/g, '<br>')}</p>
                </div>
            `;
        } else {
            throw new Error('Не получен результат анализа');
        }
        
    } catch (error) {
        console.error('Ошибка при анализе через Яндекс.GPT:', error);
        aiPlaceholder.innerHTML = `
            <p style="color: #dc2626;">
                ❌ Ошибка при анализе данных: ${error.message}
            </p>
            <p style="color: #64748b; font-size: 0.9em; margin-top: 10px;">
                Убедитесь, что настроены переменные окружения YANDEX_GPT_API_KEY и YANDEX_FOLDER_ID
            </p>
        `;
    }
}

// Инициализация кнопок переключения моделей
function initModelSelector() {
    const modelButtons = document.querySelectorAll('.model-btn');
    
    modelButtons.forEach(button => {
        button.addEventListener('click', function() {
            // Убираем активный класс со всех кнопок
            modelButtons.forEach(btn => btn.classList.remove('active'));
            
            // Добавляем активный класс к выбранной кнопке
            this.classList.add('active');
            
            // Обновляем текущую модель
            currentAIModel = this.getAttribute('data-model');
            
            // Если данные уже загружены, перезапускаем анализ с новой моделью
            if (currentTableRows && currentTableRows.length > 0) {
                analyzeWithAI(currentTableRows, currentAIModel);
            }
        });
    });
}

// Показать ошибку
function showError(message) {
    const errorDiv = document.getElementById('errorMessage');
    errorDiv.textContent = message;
    errorDiv.classList.remove('hidden');
}

// Скрыть ошибку
function hideError() {
    const errorDiv = document.getElementById('errorMessage');
    errorDiv.classList.add('hidden');
}

// Показать загрузку
function showLoading() {
    const uploadButton = document.querySelector('.upload-button');
    uploadButton.textContent = 'Загрузка...';
    uploadButton.disabled = true;
}

// Скрыть загрузку
function hideLoading() {
    const uploadButton = document.querySelector('.upload-button');
    uploadButton.textContent = 'Загрузить и проанализировать';
    uploadButton.disabled = false;
}

// Функция loadFileByName уже определена выше

// Загрузка всех данных для диаграмм
async function loadAllDataForCharts(data, chartConfig, canvas, index) {
    if (!currentFileId) {
        createChart(canvas, chartConfig, data, index);
        return;
    }
    
    try {
        const response = await fetch('/get_chart_data', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                file_id: currentFileId
            })
        });
        
        const result = await response.json();
        
        if (response.ok && result.all_data) {
            // Добавляем все данные к объекту data
            data.all_data = result.all_data;
            createChart(canvas, chartConfig, data, index);
        } else {
            // Если не удалось загрузить, используем текущие данные
            createChart(canvas, chartConfig, data, index);
        }
    } catch (error) {
        console.error('Ошибка при загрузке данных для диаграммы:', error);
        // Используем текущие данные
        createChart(canvas, chartConfig, data, index);
    }
}

// Показать кнопку скачивания PDF
function showDownloadButton() {
    const downloadBtn = document.getElementById('downloadPdfBtn');
    if (downloadBtn) {
        downloadBtn.classList.remove('hidden');
        
        // Удаляем старый обработчик, если есть, и добавляем новый
        const newBtn = downloadBtn.cloneNode(true);
        downloadBtn.parentNode.replaceChild(newBtn, downloadBtn);
        document.getElementById('downloadPdfBtn').addEventListener('click', generatePDF);
    }
}

// Генерация PDF отчета
async function generatePDF() {
    const { jsPDF } = window.jspdf;
    const downloadBtn = document.getElementById('downloadPdfBtn');
    const pdfLoading = document.getElementById('pdfLoading');
    
    // Показываем индикатор загрузки
    if (downloadBtn) downloadBtn.classList.add('hidden');
    if (pdfLoading) pdfLoading.classList.remove('hidden');
    
    try {
        const pdf = new jsPDF('p', 'mm', 'a4');
        const pageWidth = pdf.internal.pageSize.getWidth();
        const pageHeight = pdf.internal.pageSize.getHeight();
        let yPosition = 20;
        const margin = 15;
        const contentWidth = pageWidth - 2 * margin;
        
        // Заголовок отчета - создаем как изображение для поддержки кириллицы
        const titleDiv = document.createElement('div');
        titleDiv.style.fontSize = '20px';
        titleDiv.style.color = '#1e3a8a';
        titleDiv.style.fontFamily = 'Arial, sans-serif';
        titleDiv.style.padding = '10px';
        titleDiv.style.backgroundColor = '#ffffff';
        titleDiv.textContent = 'Отчет по анализу данных';
        document.body.appendChild(titleDiv);
        
        const titleCanvas = await html2canvas(titleDiv, {
            scale: 2,
            backgroundColor: '#ffffff',
            logging: false
        });
        const titleImgData = titleCanvas.toDataURL('image/jpeg', 0.9);
        const titleHeight = (titleCanvas.height * contentWidth) / titleCanvas.width;
        pdf.addImage(titleImgData, 'JPEG', margin, yPosition, contentWidth, titleHeight);
        document.body.removeChild(titleDiv);
        yPosition += titleHeight + 10;
        
        // Дата и время
        const now = new Date();
        const dateStr = now.toLocaleDateString('ru-RU') + ' ' + now.toLocaleTimeString('ru-RU');
        
        const dateDiv = document.createElement('div');
        dateDiv.style.fontSize = '10px';
        dateDiv.style.color = '#64748b';
        dateDiv.style.fontFamily = 'Arial, sans-serif';
        dateDiv.style.padding = '5px';
        dateDiv.style.backgroundColor = '#ffffff';
        dateDiv.textContent = 'Дата создания: ' + dateStr;
        document.body.appendChild(dateDiv);
        
        const dateCanvas = await html2canvas(dateDiv, {
            scale: 2,
            backgroundColor: '#ffffff',
            logging: false
        });
        const dateImgData = dateCanvas.toDataURL('image/jpeg', 0.9);
        const dateHeight = (dateCanvas.height * contentWidth) / dateCanvas.width;
        pdf.addImage(dateImgData, 'JPEG', margin, yPosition, contentWidth, dateHeight);
        document.body.removeChild(dateDiv);
        yPosition += dateHeight + 10;
        
        // Описание
        const descDiv = document.createElement('div');
        descDiv.style.fontSize = '12px';
        descDiv.style.color = '#000000';
        descDiv.style.fontFamily = 'Arial, sans-serif';
        descDiv.style.padding = '5px';
        descDiv.style.backgroundColor = '#ffffff';
        descDiv.style.width = contentWidth + 'px';
        descDiv.innerHTML = 'Данный отчет содержит результаты анализа загруженных данных,<br>включая таблицы, аналитику и визуализацию.';
        document.body.appendChild(descDiv);
        
        const descCanvas = await html2canvas(descDiv, {
            scale: 2,
            backgroundColor: '#ffffff',
            logging: false
        });
        const descImgData = descCanvas.toDataURL('image/jpeg', 0.9);
        const descHeight = (descCanvas.height * contentWidth) / descCanvas.width;
        pdf.addImage(descImgData, 'JPEG', margin, yPosition, contentWidth, descHeight);
        document.body.removeChild(descDiv);
        yPosition += descHeight + 15;
        
        // Таблица данных
        const tableSection = document.querySelector('.data-section');
        if (tableSection) {
            // Заголовок "Данные" как изображение
            const dataTitleDiv = document.createElement('div');
            dataTitleDiv.style.fontSize = '16px';
            dataTitleDiv.style.color = '#1e3a8a';
            dataTitleDiv.style.fontFamily = 'Arial, sans-serif';
            dataTitleDiv.style.padding = '5px';
            dataTitleDiv.style.backgroundColor = '#ffffff';
            dataTitleDiv.textContent = 'Данные';
            document.body.appendChild(dataTitleDiv);
            
            const dataTitleCanvas = await html2canvas(dataTitleDiv, {
                scale: 2,
                backgroundColor: '#ffffff',
                logging: false
            });
            const dataTitleImgData = dataTitleCanvas.toDataURL('image/jpeg', 0.9);
            const dataTitleHeight = (dataTitleCanvas.height * contentWidth) / dataTitleCanvas.width;
            pdf.addImage(dataTitleImgData, 'JPEG', margin, yPosition, contentWidth, dataTitleHeight);
            document.body.removeChild(dataTitleDiv);
            yPosition += dataTitleHeight + 10;
            
            // Конвертируем таблицу в изображение
            // Временно меняем шрифт на Arial для корректного рендеринга
            const allElements = tableSection.querySelectorAll('*');
            const originalFonts = [];
            allElements.forEach((el, idx) => {
                originalFonts[idx] = el.style.fontFamily;
                el.style.fontFamily = 'Arial, sans-serif';
            });
            const originalSectionFont = tableSection.style.fontFamily;
            tableSection.style.fontFamily = 'Arial, sans-serif';
            
            const tableCanvas = await html2canvas(tableSection, {
                scale: 1.5,  // Уменьшаем scale для меньшего размера файла
                backgroundColor: '#ffffff',
                logging: false,
                useCORS: true,
                allowTaint: true
            });
            
            // Восстанавливаем оригинальные шрифты
            allElements.forEach((el, idx) => {
                el.style.fontFamily = originalFonts[idx] || '';
            });
            tableSection.style.fontFamily = originalSectionFont;
            
            // Используем JPEG с качеством 0.85 для меньшего размера
            const tableImgData = tableCanvas.toDataURL('image/jpeg', 0.85);
            const tableImgWidth = contentWidth;
            const tableImgHeight = (tableCanvas.height * tableImgWidth) / tableCanvas.width;
            
            // Проверяем, помещается ли таблица на странице
            if (yPosition + tableImgHeight > pageHeight - margin) {
                pdf.addPage();
                yPosition = margin;
            }
            
            pdf.addImage(tableImgData, 'JPEG', margin, yPosition, tableImgWidth, tableImgHeight);
            yPosition += tableImgHeight + 10;
        }
        
        // Аналитика
        const analyticsSection = document.querySelector('.analytics-section');
        if (analyticsSection) {
            if (yPosition > pageHeight - 50) {
                pdf.addPage();
                yPosition = margin;
            }
            
            pdf.setFontSize(16);
            pdf.setTextColor(30, 58, 138);
            // Заголовок "Аналитика" уже создан выше как изображение
            yPosition += 10;
            
            const analyticsElements = analyticsSection.querySelectorAll('*');
            const originalAnalyticsFonts = [];
            analyticsElements.forEach((el, idx) => {
                originalAnalyticsFonts[idx] = el.style.fontFamily;
                el.style.fontFamily = 'Arial, sans-serif';
            });
            const originalAnalyticsFont = analyticsSection.style.fontFamily;
            analyticsSection.style.fontFamily = 'Arial, sans-serif';
            
            const analyticsCanvas = await html2canvas(analyticsSection, {
                scale: 1.5,  // Уменьшаем scale
                backgroundColor: '#ffffff',
                logging: false,
                useCORS: true,
                allowTaint: true
            });
            
            analyticsElements.forEach((el, idx) => {
                el.style.fontFamily = originalAnalyticsFonts[idx] || '';
            });
            analyticsSection.style.fontFamily = originalAnalyticsFont;
            
            const analyticsImgData = analyticsCanvas.toDataURL('image/jpeg', 0.85);
            const analyticsImgWidth = contentWidth;
            const analyticsImgHeight = (analyticsCanvas.height * analyticsImgWidth) / analyticsCanvas.width;
            
            if (yPosition + analyticsImgHeight > pageHeight - margin) {
                pdf.addPage();
                yPosition = margin;
            }
            
            pdf.addImage(analyticsImgData, 'JPEG', margin, yPosition, analyticsImgWidth, analyticsImgHeight);
            yPosition += analyticsImgHeight + 10;
        }
        
        // Диаграммы
        const chartsSection = document.querySelector('.charts-section');
        if (chartsSection) {
            const chartCards = chartsSection.querySelectorAll('.chart-card');
            
            for (let i = 0; i < chartCards.length; i++) {
                if (yPosition > pageHeight - 100) {
                    pdf.addPage();
                    yPosition = margin;
                }
                
                if (i === 0) {
                    // Заголовок "Визуализация" как изображение для поддержки кириллицы
                    const vizTitleDiv = document.createElement('div');
                    vizTitleDiv.style.fontSize = '16px';
                    vizTitleDiv.style.color = '#1e3a8a';
                    vizTitleDiv.style.fontFamily = 'Arial, sans-serif';
                    vizTitleDiv.style.padding = '5px';
                    vizTitleDiv.style.backgroundColor = '#ffffff';
                    vizTitleDiv.textContent = 'Визуализация';
                    document.body.appendChild(vizTitleDiv);
                    
                    const vizTitleCanvas = await html2canvas(vizTitleDiv, {
                        scale: 2,
                        backgroundColor: '#ffffff',
                        logging: false
                    });
                    const vizTitleImgData = vizTitleCanvas.toDataURL('image/jpeg', 0.9);
                    const vizTitleHeight = (vizTitleCanvas.height * contentWidth) / vizTitleCanvas.width;
                    pdf.addImage(vizTitleImgData, 'JPEG', margin, yPosition, contentWidth, vizTitleHeight);
                    document.body.removeChild(vizTitleDiv);
                    yPosition += vizTitleHeight + 10;
                }
                
                // Для диаграмм используем canvas напрямую из Chart.js
                const chartCanvas = chartCards[i].querySelector('canvas');
                if (chartCanvas) {
                    // Используем canvas диаграммы напрямую с JPEG сжатием
                    const chartImgData = chartCanvas.toDataURL('image/jpeg', 0.9);
                    const chartImgWidth = contentWidth;
                    const chartImgHeight = (chartCanvas.height * chartImgWidth) / chartCanvas.width;
                    
                    if (yPosition + chartImgHeight > pageHeight - margin) {
                        pdf.addPage();
                        yPosition = margin;
                    }
                    
                    pdf.addImage(chartImgData, 'JPEG', margin, yPosition, chartImgWidth, chartImgHeight);
                    yPosition += chartImgHeight + 10;
                    continue;
                }
                
                // Если canvas не найден, используем html2canvas
                const chartElements = chartCards[i].querySelectorAll('*');
                const originalChartFonts = [];
                chartElements.forEach((el, idx) => {
                    originalChartFonts[idx] = el.style.fontFamily;
                    el.style.fontFamily = 'Arial, sans-serif';
                });
                const originalChartFont = chartCards[i].style.fontFamily;
                chartCards[i].style.fontFamily = 'Arial, sans-serif';
                
                const chartCanvasImg = await html2canvas(chartCards[i], {
                    scale: 1.5,  // Уменьшаем scale
                    backgroundColor: '#ffffff',
                    logging: false,
                    useCORS: true,
                    allowTaint: true
                });
                
                chartElements.forEach((el, idx) => {
                    el.style.fontFamily = originalChartFonts[idx] || '';
                });
                chartCards[i].style.fontFamily = originalChartFont;
                
                const chartImgData = chartCanvasImg.toDataURL('image/jpeg', 0.85);
                const chartImgWidth = contentWidth;
                const chartImgHeight = (chartCanvasImg.height * chartImgWidth) / chartCanvasImg.width;
                
                if (yPosition + chartImgHeight > pageHeight - margin) {
                    pdf.addPage();
                    yPosition = margin;
                }
                
                pdf.addImage(chartImgData, 'JPEG', margin, yPosition, chartImgWidth, chartImgHeight);
                yPosition += chartImgHeight + 10;
            }
        }
        
        // Анализ от нейросети
        const aiSection = document.querySelector('.ai-section');
        if (aiSection) {
            if (yPosition > pageHeight - 50) {
                pdf.addPage();
                yPosition = margin;
            }
            
            // Заголовок "Анализ от нейросети" как изображение для поддержки кириллицы
            const aiTitleDiv = document.createElement('div');
            aiTitleDiv.style.fontSize = '16px';
            aiTitleDiv.style.color = '#1e3a8a';
            aiTitleDiv.style.fontFamily = 'Arial, sans-serif';
            aiTitleDiv.style.padding = '5px';
            aiTitleDiv.style.backgroundColor = '#ffffff';
            aiTitleDiv.textContent = 'Анализ от нейросети';
            document.body.appendChild(aiTitleDiv);
            
            const aiTitleCanvas = await html2canvas(aiTitleDiv, {
                scale: 2,
                backgroundColor: '#ffffff',
                logging: false
            });
            const aiTitleImgData = aiTitleCanvas.toDataURL('image/jpeg', 0.9);
            const aiTitleHeight = (aiTitleCanvas.height * contentWidth) / aiTitleCanvas.width;
            pdf.addImage(aiTitleImgData, 'JPEG', margin, yPosition, contentWidth, aiTitleHeight);
            document.body.removeChild(aiTitleDiv);
            yPosition += aiTitleHeight + 10;
            
            const aiElements = aiSection.querySelectorAll('*');
            const originalAiFonts = [];
            aiElements.forEach((el, idx) => {
                originalAiFonts[idx] = el.style.fontFamily;
                el.style.fontFamily = 'Arial, sans-serif';
            });
            const originalAiFont = aiSection.style.fontFamily;
            aiSection.style.fontFamily = 'Arial, sans-serif';
            
            const aiCanvas = await html2canvas(aiSection, {
                scale: 1.5,  // Уменьшаем scale
                backgroundColor: '#ffffff',
                logging: false,
                useCORS: true,
                allowTaint: true
            });
            
            aiElements.forEach((el, idx) => {
                el.style.fontFamily = originalAiFonts[idx] || '';
            });
            aiSection.style.fontFamily = originalAiFont;
            
            const aiImgData = aiCanvas.toDataURL('image/jpeg', 0.85);
            const aiImgWidth = contentWidth;
            const aiImgHeight = (aiCanvas.height * aiImgWidth) / aiCanvas.width;
            
            if (yPosition + aiImgHeight > pageHeight - margin) {
                pdf.addPage();
                yPosition = margin;
            }
            
            pdf.addImage(aiImgData, 'JPEG', margin, yPosition, aiImgWidth, aiImgHeight);
        }
        
        // Сохраняем PDF
        const fileName = `Отчет_${now.toISOString().split('T')[0]}.pdf`;
        pdf.save(fileName);
        
        // Скрываем индикатор загрузки и показываем кнопку
        if (pdfLoading) pdfLoading.classList.add('hidden');
        if (downloadBtn) downloadBtn.classList.remove('hidden');
        
    } catch (error) {
        console.error('Ошибка при генерации PDF:', error);
        alert('Произошла ошибка при генерации PDF отчета. Попробуйте еще раз.');
        
        // Скрываем индикатор загрузки и показываем кнопку
        if (pdfLoading) pdfLoading.classList.add('hidden');
        if (downloadBtn) downloadBtn.classList.remove('hidden');
    }
}
