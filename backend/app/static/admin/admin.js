// API 基础 URL
const API_BASE = '/api/oral';

// 当前状态
let currentTab = 'courses';
let courses = [];
let chapters = [];
let words = [];

// 初始化
document.addEventListener('DOMContentLoaded', () => {
    loadCourses();
    setupForms();
});

// 切换标签页
function switchTab(tab) {
    currentTab = tab;
    
    // 更新标签样式
    document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
    event.target.classList.add('active');
    
    // 更新内容
    document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
    document.getElementById(`${tab}-tab`).classList.add('active');
    
    // 加载对应数据
    if (tab === 'courses') {
        loadCourses();
    } else if (tab === 'chapters') {
        loadCoursesForFilter();
    } else if (tab === 'words') {
        loadChaptersForFilter();
    } else if (tab === 'stats') {
        loadStats();
    }
}

// ============ 课程管理 ============

async function loadCourses() {
    try {
        const response = await fetch(`${API_BASE}/courses`);
        courses = await response.json();
        renderCourses();
    } catch (error) {
        showError('加载课程失败: ' + error.message);
    }
}

function renderCourses() {
    const container = document.getElementById('courses-list');
    
    if (courses.length === 0) {
        container.innerHTML = `
            <div class="empty-state">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253"/>
                </svg>
                <p>暂无课程数据</p>
                <p style="font-size: 14px; margin-top: 10px;">点击"新建课程"按钮开始创建</p>
            </div>
        `;
        return;
    }
    
    container.innerHTML = `
        <table>
            <thead>
                <tr>
                    <th>ID</th>
                    <th>课程名称</th>
                    <th>描述</th>
                    <th>难度</th>
                    <th>章节数</th>
                    <th>状态</th>
                    <th>创建时间</th>
                    <th>操作</th>
                </tr>
            </thead>
            <tbody>
                ${courses.map(course => `
                    <tr>
                        <td>${course.id}</td>
                        <td><strong>${course.name}</strong></td>
                        <td>${course.description || '-'}</td>
                        <td><span class="badge badge-info">${getLevelText(course.level)}</span></td>
                        <td>${course.chapters?.length || 0}</td>
                        <td><span class="badge ${course.is_active ? 'badge-success' : 'badge-danger'}">${course.is_active ? '启用' : '禁用'}</span></td>
                        <td>${formatDate(course.created_at)}</td>
                        <td>
                            <div class="action-buttons">
                                <button class="btn btn-sm btn-primary" onclick="editCourse(${course.id})">编辑</button>
                                <button class="btn btn-sm btn-danger" onclick="deleteCourse(${course.id})">删除</button>
                            </div>
                        </td>
                    </tr>
                `).join('')}
            </tbody>
        </table>
    `;
}

function openCourseModal(courseId = null) {
    const modal = document.getElementById('course-modal');
    const title = document.getElementById('course-modal-title');
    const form = document.getElementById('course-form');
    
    form.reset();
    
    if (courseId) {
        title.textContent = '编辑课程';
        const course = courses.find(c => c.id === courseId);
        if (course) {
            document.getElementById('course-id').value = course.id;
            document.getElementById('course-name').value = course.name;
            document.getElementById('course-description').value = course.description || '';
            document.getElementById('course-level').value = course.level || 'beginner';
            document.getElementById('course-active').checked = course.is_active;
        }
    } else {
        title.textContent = '新建课程';
        document.getElementById('course-id').value = '';
    }
    
    modal.classList.add('active');
}

function closeCourseModal() {
    document.getElementById('course-modal').classList.remove('active');
}

async function editCourse(id) {
    openCourseModal(id);
}

async function deleteCourse(id) {
    if (!confirm('确定要删除这个课程吗？这将同时删除所有相关章节和单词。')) {
        return;
    }
    
    try {
        await fetch(`${API_BASE}/courses/${id}`, { method: 'DELETE' });
        showSuccess('课程删除成功');
        loadCourses();
    } catch (error) {
        showError('删除失败: ' + error.message);
    }
}

// ============ 章节管理 ============

async function loadCoursesForFilter() {
    try {
        const response = await fetch(`${API_BASE}/courses`);
        courses = await response.json();
        
        const select = document.getElementById('chapter-course-filter');
        select.innerHTML = '<option value="">选择课程</option>' + 
            courses.map(c => `<option value="${c.id}">${c.name}</option>`).join('');
    } catch (error) {
        showError('加载课程失败: ' + error.message);
    }
}

async function loadChapters() {
    const courseId = document.getElementById('chapter-course-filter').value;
    
    if (!courseId) {
        document.getElementById('chapters-list').innerHTML = '<div class="loading">请先选择课程</div>';
        return;
    }
    
    try {
        const response = await fetch(`${API_BASE}/courses/${courseId}/chapters`);
        chapters = await response.json();
        renderChapters();
    } catch (error) {
        showError('加载章节失败: ' + error.message);
    }
}

function renderChapters() {
    const container = document.getElementById('chapters-list');
    
    if (chapters.length === 0) {
        container.innerHTML = `
            <div class="empty-state">
                <p>该课程暂无章节</p>
                <p style="font-size: 14px; margin-top: 10px;">点击"新建章节"按钮开始创建</p>
            </div>
        `;
        return;
    }
    
    container.innerHTML = `
        <table>
            <thead>
                <tr>
                    <th>ID</th>
                    <th>序号</th>
                    <th>章节名称</th>
                    <th>描述</th>
                    <th>单词数</th>
                    <th>状态</th>
                    <th>创建时间</th>
                    <th>操作</th>
                </tr>
            </thead>
            <tbody>
                ${chapters.map(chapter => `
                    <tr>
                        <td>${chapter.id}</td>
                        <td>${chapter.chapter_number}</td>
                        <td><strong>${chapter.name}</strong></td>
                        <td>${chapter.description || '-'}</td>
                        <td>${chapter.words?.length || 0}</td>
                        <td><span class="badge ${chapter.is_active ? 'badge-success' : 'badge-danger'}">${chapter.is_active ? '启用' : '禁用'}</span></td>
                        <td>${formatDate(chapter.created_at)}</td>
                        <td>
                            <div class="action-buttons">
                                <button class="btn btn-sm btn-primary" onclick="editChapter(${chapter.id})">编辑</button>
                                <button class="btn btn-sm btn-danger" onclick="deleteChapter(${chapter.id})">删除</button>
                            </div>
                        </td>
                    </tr>
                `).join('')}
            </tbody>
        </table>
    `;
}

function openChapterModal(chapterId = null) {
    const modal = document.getElementById('chapter-modal');
    const title = document.getElementById('chapter-modal-title');
    const form = document.getElementById('chapter-form');
    
    form.reset();
    
    // 填充课程选择
    const courseSelect = document.getElementById('chapter-course-id');
    courseSelect.innerHTML = courses.map(c => `<option value="${c.id}">${c.name}</option>`).join('');
    
    if (chapterId) {
        title.textContent = '编辑章节';
        const chapter = chapters.find(c => c.id === chapterId);
        if (chapter) {
            document.getElementById('chapter-id').value = chapter.id;
            document.getElementById('chapter-course-id').value = chapter.course_id;
            document.getElementById('chapter-number').value = chapter.chapter_number;
            document.getElementById('chapter-name').value = chapter.name;
            document.getElementById('chapter-description').value = chapter.description || '';
            document.getElementById('chapter-active').checked = chapter.is_active;
        }
    } else {
        title.textContent = '新建章节';
        document.getElementById('chapter-id').value = '';
        const selectedCourse = document.getElementById('chapter-course-filter').value;
        if (selectedCourse) {
            courseSelect.value = selectedCourse;
        }
    }
    
    modal.classList.add('active');
}

function closeChapterModal() {
    document.getElementById('chapter-modal').classList.remove('active');
}

async function editChapter(id) {
    openChapterModal(id);
}

async function deleteChapter(id) {
    if (!confirm('确定要删除这个章节吗？这将同时删除所有相关单词。')) {
        return;
    }
    
    try {
        await fetch(`${API_BASE}/chapters/${id}`, { method: 'DELETE' });
        showSuccess('章节删除成功');
        loadChapters();
    } catch (error) {
        showError('删除失败: ' + error.message);
    }
}

// ============ 单词管理 ============

async function loadChaptersForFilter() {
    try {
        const response = await fetch(`${API_BASE}/courses`);
        courses = await response.json();
        
        const select = document.getElementById('word-chapter-filter');
        let options = '<option value="">选择章节</option>';
        
        for (const course of courses) {
            const chaptersResponse = await fetch(`${API_BASE}/courses/${course.id}/chapters`);
            const courseChapters = await chaptersResponse.json();
            
            if (courseChapters.length > 0) {
                options += `<optgroup label="${course.name}">`;
                courseChapters.forEach(ch => {
                    options += `<option value="${ch.id}">${ch.name}</option>`;
                });
                options += '</optgroup>';
            }
        }
        
        select.innerHTML = options;
    } catch (error) {
        showError('加载章节失败: ' + error.message);
    }
}

async function loadWords() {
    const chapterId = document.getElementById('word-chapter-filter').value;
    
    if (!chapterId) {
        document.getElementById('words-list').innerHTML = '<div class="loading">请先选择章节</div>';
        return;
    }
    
    try {
        const response = await fetch(`${API_BASE}/chapters/${chapterId}/words`);
        words = await response.json();
        renderWords();
    } catch (error) {
        showError('加载单词失败: ' + error.message);
    }
}

function renderWords() {
    const container = document.getElementById('words-list');
    
    if (words.length === 0) {
        container.innerHTML = `
            <div class="empty-state">
                <p>该章节暂无单词</p>
                <p style="font-size: 14px; margin-top: 10px;">点击"新建单词"按钮开始创建</p>
            </div>
        `;
        return;
    }
    
    container.innerHTML = `
        <table>
            <thead>
                <tr>
                    <th>ID</th>
                    <th>序号</th>
                    <th>单词</th>
                    <th>音标</th>
                    <th>翻译</th>
                    <th>难度</th>
                    <th>最近练习</th>
                    <th>操作</th>
                </tr>
            </thead>
            <tbody>
                ${words.map(word => `
                    <tr>
                        <td>${word.id}</td>
                        <td>${word.word_number}</td>
                        <td><strong>${word.content}</strong></td>
                        <td>${word.phonetic || '-'}</td>
                        <td>${word.translation || '-'}</td>
                        <td><span class="badge badge-info">难度 ${word.difficulty || 1}</span></td>
                        <td>${word.last_practice_score ? `${word.last_practice_score}分` : '-'}</td>
                        <td>
                            <div class="action-buttons">
                                <button class="btn btn-sm btn-primary" onclick="editWord(${word.id})">编辑</button>
                                <button class="btn btn-sm btn-danger" onclick="deleteWord(${word.id})">删除</button>
                            </div>
                        </td>
                    </tr>
                `).join('')}
            </tbody>
        </table>
    `;
}

function openWordModal(wordId = null) {
    const modal = document.getElementById('word-modal');
    const title = document.getElementById('word-modal-title');
    const form = document.getElementById('word-form');
    
    form.reset();
    
    // 填充章节选择
    loadChaptersForWordModal();
    
    if (wordId) {
        title.textContent = '编辑单词';
        const word = words.find(w => w.id === wordId);
        if (word) {
            document.getElementById('word-id').value = word.id;
            document.getElementById('word-chapter-id').value = word.chapter_id;
            document.getElementById('word-number').value = word.word_number;
            document.getElementById('word-content').value = word.content;
            document.getElementById('word-phonetic').value = word.phonetic || '';
            document.getElementById('word-translation').value = word.translation || '';
            document.getElementById('word-example').value = word.example_sentence || '';
            document.getElementById('word-difficulty').value = word.difficulty || 1;
        }
    } else {
        title.textContent = '新建单词';
        document.getElementById('word-id').value = '';
        const selectedChapter = document.getElementById('word-chapter-filter').value;
        if (selectedChapter) {
            setTimeout(() => {
                document.getElementById('word-chapter-id').value = selectedChapter;
            }, 100);
        }
    }
    
    modal.classList.add('active');
}

async function loadChaptersForWordModal() {
    try {
        const response = await fetch(`${API_BASE}/courses`);
        const courses = await response.json();
        
        const select = document.getElementById('word-chapter-id');
        let options = '';
        
        for (const course of courses) {
            const chaptersResponse = await fetch(`${API_BASE}/courses/${course.id}/chapters`);
            const courseChapters = await chaptersResponse.json();
            
            if (courseChapters.length > 0) {
                options += `<optgroup label="${course.name}">`;
                courseChapters.forEach(ch => {
                    options += `<option value="${ch.id}">${ch.name}</option>`;
                });
                options += '</optgroup>';
            }
        }
        
        select.innerHTML = options;
    } catch (error) {
        console.error('加载章节失败:', error);
    }
}

function closeWordModal() {
    document.getElementById('word-modal').classList.remove('active');
}

async function editWord(id) {
    openWordModal(id);
}

async function deleteWord(id) {
    if (!confirm('确定要删除这个单词吗?')) {
        return;
    }
    
    try {
        await fetch(`${API_BASE}/words/${id}`, { method: 'DELETE' });
        showSuccess('单词删除成功');
        loadWords();
    } catch (error) {
        showError('删除失败: ' + error.message);
    }
}

// ============ 数据统计 ============

async function loadStats() {
    try {
        const response = await fetch(`${API_BASE}/stats`);
        const stats = await response.json();
        renderStats(stats);
    } catch (error) {
        showError('加载统计失败: ' + error.message);
    }
}

function renderStats(stats) {
    const container = document.getElementById('stats-content');
    container.innerHTML = `
        <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 20px; margin-bottom: 30px;">
            <div style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 30px; border-radius: 12px;">
                <h3 style="font-size: 16px; margin-bottom: 10px; opacity: 0.9;">总课程数</h3>
                <p style="font-size: 36px; font-weight: bold;">${stats.total_courses || 0}</p>
            </div>
            <div style="background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%); color: white; padding: 30px; border-radius: 12px;">
                <h3 style="font-size: 16px; margin-bottom: 10px; opacity: 0.9;">总章节数</h3>
                <p style="font-size: 36px; font-weight: bold;">${stats.total_chapters || 0}</p>
            </div>
            <div style="background: linear-gradient(135deg, #4facfe 0%, #00f2fe 100%); color: white; padding: 30px; border-radius: 12px;">
                <h3 style="font-size: 16px; margin-bottom: 10px; opacity: 0.9;">总单词数</h3>
                <p style="font-size: 36px; font-weight: bold;">${stats.total_words || 0}</p>
            </div>
            <div style="background: linear-gradient(135deg, #43e97b 0%, #38f9d7 100%); color: white; padding: 30px; border-radius: 12px;">
                <h3 style="font-size: 16px; margin-bottom: 10px; opacity: 0.9;">总用户数</h3>
                <p style="font-size: 36px; font-weight: bold;">${stats.total_users || 0}</p>
            </div>
        </div>
        
        <h3 style="margin-bottom: 20px;">最近练习记录</h3>
        ${stats.recent_practices && stats.recent_practices.length > 0 ? `
            <table>
                <thead>
                    <tr>
                        <th>用户ID</th>
                        <th>课程</th>
                        <th>章节</th>
                        <th>练习单词数</th>
                        <th>正确率</th>
                        <th>平均分</th>
                        <th>时长</th>
                        <th>时间</th>
                        <th>操作</th>
                    </tr>
                </thead>
                <tbody>
                    ${stats.recent_practices.map(p => {
                        const taskId = p.task_id || p.user_id + '_' + p.created_at;
                        return `
                        <tr>
                            <td>${p.user_id}</td>
                            <td>${p.course_name || '-'}</td>
                            <td>${p.chapter_name || '-'}</td>
                            <td>${p.total_words || 0}</td>
                            <td>${p.total_words > 0 ? Math.round((p.correct_count / p.total_words) * 100) : 0}%</td>
                            <td>${p.average_score ? p.average_score.toFixed(1) : 0}分</td>
                            <td>${p.duration || 0}秒</td>
                            <td>${formatDate(p.created_at)}</td>
                            <td><button class="btn btn-sm btn-primary" onclick="viewRecordDetail('${taskId}')">详情</button></td>
                        </tr>
                    `}).join('')}
                </tbody>
            </table>
        ` : '<p style="text-align: center; padding: 40px; color: #6c757d;">暂无练习记录</p>'}
    `;
}

// ============ 表单提交 ============

function setupForms() {
    // 课程表单
    document.getElementById('course-form').addEventListener('submit', async (e) => {
        e.preventDefault();
        
        const id = document.getElementById('course-id').value;
        const data = {
            name: document.getElementById('course-name').value,
            description: document.getElementById('course-description').value,
            level: document.getElementById('course-level').value,
            is_active: document.getElementById('course-active').checked
        };
        
        try {
            const url = id ? `${API_BASE}/courses/${id}` : `${API_BASE}/courses`;
            const method = id ? 'PUT' : 'POST';
            
            await fetch(url, {
                method,
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(data)
            });
            
            showSuccess(id ? '课程更新成功' : '课程创建成功');
            closeCourseModal();
            loadCourses();
        } catch (error) {
            showError('保存失败: ' + error.message);
        }
    });
    
    // 章节表单
    document.getElementById('chapter-form').addEventListener('submit', async (e) => {
        e.preventDefault();
        
        const id = document.getElementById('chapter-id').value;
        const data = {
            course_id: parseInt(document.getElementById('chapter-course-id').value),
            chapter_number: parseInt(document.getElementById('chapter-number').value),
            name: document.getElementById('chapter-name').value,
            description: document.getElementById('chapter-description').value,
            is_active: document.getElementById('chapter-active').checked
        };
        
        try {
            const url = id ? `${API_BASE}/chapters/${id}` : `${API_BASE}/chapters`;
            const method = id ? 'PUT' : 'POST';
            
            await fetch(url, {
                method,
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(data)
            });
            
            showSuccess(id ? '章节更新成功' : '章节创建成功');
            closeChapterModal();
            loadChapters();
        } catch (error) {
            showError('保存失败: ' + error.message);
        }
    });
    
    // 单词表单
    document.getElementById('word-form').addEventListener('submit', async (e) => {
        e.preventDefault();
        
        const id = document.getElementById('word-id').value;
        const data = {
            chapter_id: parseInt(document.getElementById('word-chapter-id').value),
            word_number: parseInt(document.getElementById('word-number').value),
            content: document.getElementById('word-content').value,
            phonetic: document.getElementById('word-phonetic').value,
            translation: document.getElementById('word-translation').value,
            example_sentence: document.getElementById('word-example').value,
            difficulty: parseInt(document.getElementById('word-difficulty').value)
        };
        
        try {
            const url = id ? `${API_BASE}/words/${id}` : `${API_BASE}/words`;
            const method = id ? 'PUT' : 'POST';
            
            await fetch(url, {
                method,
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(data)
            });
            
            showSuccess(id ? '单词更新成功' : '单词创建成功');
            closeWordModal();
            loadWords();
        } catch (error) {
            showError('保存失败: ' + error.message);
        }
    });
}

// ============ 工具函数 ============

function getLevelText(level) {
    const levels = {
        'beginner': '初级',
        'intermediate': '中级',
        'advanced': '高级'
    };
    return levels[level] || level;
}

function formatDate(dateStr) {
    if (!dateStr) return '-';
    const date = new Date(dateStr);
    return date.toLocaleString('zh-CN', { 
        year: 'numeric', 
        month: '2-digit', 
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit'
    });
}

function showSuccess(message) {
    showAlert(message, 'success');
}

function showError(message) {
    showAlert(message, 'error');
}

function showAlert(message, type) {
    const alert = document.createElement('div');
    alert.className = `alert alert-${type}`;
    alert.textContent = message;
    alert.style.position = 'fixed';
    alert.style.top = '20px';
    alert.style.right = '20px';
    alert.style.zIndex = '9999';
    alert.style.minWidth = '300px';
    
    document.body.appendChild(alert);
    
    setTimeout(() => {
        alert.remove();
    }, 3000);
}

// 查看练习记录详情
async function viewRecordDetail(taskId) {
    try {
        const response = await fetch(`${API_BASE}/records/${taskId}`);
        const record = await response.json();
        
        // 创建详情模态框
        const modal = document.createElement('div');
        modal.className = 'modal active';
        modal.innerHTML = `
            <div class="modal-content" style="max-width: 900px;">
                <div class="modal-header">
                    <h3>练习记录详情</h3>
                    <button class="close-btn" onclick="this.closest('.modal').remove()">&times;</button>
                </div>
                <div style="max-height: 70vh; overflow-y: auto;">
                    <div style="display: grid; grid-template-columns: repeat(2, 1fr); gap: 20px; margin-bottom: 20px;">
                        <div>
                            <p><strong>用户ID:</strong> ${record.user_id}</p>
                            <p><strong>课程:</strong> ${record.course_name || '-'}</p>
                            <p><strong>章节:</strong> ${record.chapter_name || '-'}</p>
                        </div>
                        <div>
                            <p><strong>开始时间:</strong> ${formatDate(record.start_time)}</p>
                            <p><strong>结束时间:</strong> ${record.end_time ? formatDate(record.end_time) : '-'}</p>
                            <p><strong>时长:</strong> ${record.duration || 0}秒</p>
                        </div>
                    </div>
                    
                    <div style="display: grid; grid-template-columns: repeat(4, 1fr); gap: 15px; margin-bottom: 20px;">
                        <div style="background: #f8f9fa; padding: 15px; border-radius: 6px; text-align: center;">
                            <p style="color: #6c757d; font-size: 12px; margin-bottom: 5px;">练习单词数</p>
                            <p style="font-size: 24px; font-weight: bold; color: #4a90e2;">${record.total_words || 0}</p>
                        </div>
                        <div style="background: #f8f9fa; padding: 15px; border-radius: 6px; text-align: center;">
                            <p style="color: #6c757d; font-size: 12px; margin-bottom: 5px;">正确数</p>
                            <p style="font-size: 24px; font-weight: bold; color: #28a745;">${record.correct_count || 0}</p>
                        </div>
                        <div style="background: #f8f9fa; padding: 15px; border-radius: 6px; text-align: center;">
                            <p style="color: #6c757d; font-size: 12px; margin-bottom: 5px;">错误数</p>
                            <p style="font-size: 24px; font-weight: bold; color: #dc3545;">${record.wrong_count || 0}</p>
                        </div>
                        <div style="background: #f8f9fa; padding: 15px; border-radius: 6px; text-align: center;">
                            <p style="color: #6c757d; font-size: 12px; margin-bottom: 5px;">平均分</p>
                            <p style="font-size: 24px; font-weight: bold; color: #4a90e2;">${record.average_score ? record.average_score.toFixed(1) : 0}</p>
                        </div>
                    </div>
                    
                    ${record.summary ? `
                        <div style="background: #f8f9fa; padding: 20px; border-radius: 6px; margin-bottom: 20px;">
                            <h4 style="margin-bottom: 10px; color: #333;">AI 摘要</h4>
                            <p style="line-height: 1.6; color: #555;">${record.summary}</p>
                        </div>
                    ` : ''}
                    
                    ${record.words_practiced && record.words_practiced.length > 0 ? `
                        <div style="margin-bottom: 20px;">
                            <h4 style="margin-bottom: 10px; color: #333;">练习单词列表</h4>
                            <div style="display: grid; gap: 10px;">
                                ${record.words_practiced.map(word => {
                                    const isCorrect = record.words_correct && record.words_correct.includes(word);
                                    const isWrong = record.words_wrong && record.words_wrong.includes(word);
                                    const bgColor = isCorrect ? '#d4edda' : (isWrong ? '#f8d7da' : '#f8f9fa');
                                    const icon = isCorrect ? '✓' : (isWrong ? '✗' : '');
                                    return `
                                        <div style="background: ${bgColor}; padding: 10px 15px; border-radius: 6px; display: flex; justify-content: space-between; align-items: center;">
                                            <span style="font-weight: 500;">${word}</span>
                                            <span style="font-size: 18px;">${icon}</span>
                                        </div>
                                    `;
                                }).join('')}
                            </div>
                        </div>
                    ` : ''}
                    
                    ${record.conversation_log && record.conversation_log.length > 0 ? `
                        <div>
                            <h4 style="margin-bottom: 10px; color: #333;">对话记录</h4>
                            <div style="background: #f8f9fa; padding: 20px; border-radius: 6px; max-height: 400px; overflow-y: auto;">
                                ${record.conversation_log.map(msg => {
                                    const isUser = msg.role === 'user';
                                    const bgColor = isUser ? '#e3f2fd' : '#fff';
                                    const align = isUser ? 'right' : 'left';
                                    return `
                                        <div style="margin-bottom: 15px; text-align: ${align};">
                                            <div style="display: inline-block; max-width: 70%; background: ${bgColor}; padding: 10px 15px; border-radius: 8px; text-align: left;">
                                                <p style="font-size: 12px; color: #6c757d; margin-bottom: 5px;">${isUser ? '用户' : 'AI'}</p>
                                                <p style="line-height: 1.5; color: #333;">${msg.content}</p>
                                            </div>
                                        </div>
                                    `;
                                }).join('')}
                            </div>
                        </div>
                    ` : ''}
                </div>
            </div>
        `;
        
        document.body.appendChild(modal);
        
        // 点击模态框外部关闭
        modal.addEventListener('click', (e) => {
            if (e.target === modal) {
                modal.remove();
            }
        });
    } catch (error) {
        showError('加载详情失败: ' + error.message);
    }
}
