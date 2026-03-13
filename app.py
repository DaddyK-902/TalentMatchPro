"""
TalentMatch Pro MVP - 智能简历筛选匹配工具
基于 Streamlit + 规则引擎
无需显卡，完全本地运行
支持 PDF、DOCX、TXT 格式简历
专注基金行业JD
"""

import streamlit as st
import pandas as pd
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import re
import os
from datetime import datetime
import json

# PDF和DOCX解析
try:
    import PyPDF2
except ImportError:
    PyPDF2 = None

try:
    import docx
except ImportError:
    docx = None

# ==================== 配置 ====================
st.set_page_config(
    page_title="TalentMatch Pro - 智能简历筛选",
    page_icon="🎯",
    layout="wide"
)

# 自定义样式
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        color: #2563EB;
        margin-bottom: 1rem;
    }
    .sub-header {
        font-size: 1.5rem;
        font-weight: 600;
        color: #1E293B;
        margin-top: 1.5rem;
        margin-bottom: 1rem;
    }
    .match-score-high {
        background-color: #10B981;
        color: white;
        padding: 0.25rem 0.75rem;
        border-radius: 1rem;
        font-weight: bold;
    }
    .match-score-medium {
        background-color: #F59E0B;
        color: white;
        padding: 0.25rem 0.75rem;
        border-radius: 1rem;
        font-weight: bold;
    }
    .match-score-low {
        background-color: #EF4444;
        color: white;
        padding: 0.25rem 0.75rem;
        border-radius: 1rem;
        font-weight: bold;
    }
    .skill-tag {
        background-color: #E0F2FE;
        color: #0369A1;
        padding: 0.2rem 0.5rem;
        border-radius: 0.5rem;
        font-size: 0.85rem;
        margin: 0.2rem;
        display: inline-block;
    }
    .info-card {
        background-color: #F8FAFC;
        border-left: 4px solid #2563EB;
        padding: 1rem;
        margin: 0.5rem 0;
        border-radius: 0 0.5rem 0.5rem 0;
    }
    .jd-card {
        background-color: #F0FDF4;
        border-left: 4px solid #10B981;
        padding: 1rem;
        margin: 0.5rem 0;
        border-radius: 0 0.5rem 0.5rem 0;
    }
    .metric-card {
        background: white;
        padding: 1.5rem;
        border-radius: 0.75rem;
        box-shadow: 0 1px 3px rgba(0,0,0,0.1);
        text-align: center;
    }
    /* 候选人卡片样式 */
    .candidate-card {
        background: white;
        border: 1px solid #E2E8F0;
        border-radius: 0.75rem;
        padding: 1rem;
        margin-bottom: 0.75rem;
        transition: all 0.2s;
    }
    .candidate-card:hover {
        box-shadow: 0 4px 6px rgba(0,0,0,0.1);
        transform: translateY(-2px);
    }
    /* 左右分栏布局 */
    .split-view {
        display: flex;
        gap: 1rem;
    }
    .split-left {
        width: 35%;
        min-width: 300px;
    }
    .split-right {
        flex: 1;
    }
</style>
""", unsafe_allow_html=True)

# ==================== 会话状态 ====================
if 'candidates' not in st.session_state:
    st.session_state.candidates = []
if 'jd_text' not in st.session_state:
    st.session_state.jd_text = ""
if 'match_results' not in st.session_state:
    st.session_state.match_results = []

# ==================== 文件解析 ====================

def extract_text_from_pdf(file):
    """从PDF提取文本"""
    if PyPDF2 is None:
        st.error("请安装 PyPDF2: pip install PyPDF2")
        return ""

    try:
        pdf_reader = PyPDF2.PdfReader(file)
        text = ""
        for page in pdf_reader.pages:
            text += page.extract_text() + "\n"
        return text
    except Exception as e:
        st.error(f"PDF解析失败: {str(e)}")
        return ""

def extract_text_from_docx(file):
    """从DOCX提取文本"""
    if docx is None:
        st.error("请安装 python-docx: pip install python-docx")
        return ""

    try:
        doc = docx.Document(file)
        text = ""
        for paragraph in doc.paragraphs:
            text += paragraph.text + "\n"
        return text
    except Exception as e:
        st.error(f"DOCX解析失败: {str(e)}")
        return ""

def extract_text_from_file(file):
    """根据文件类型提取文本"""
    file_name = file.name.lower()

    if file_name.endswith('.pdf'):
        return extract_text_from_pdf(file)
    elif file_name.endswith('.docx'):
        return extract_text_from_docx(file)
    elif file_name.endswith('.txt'):
        return file.getvalue().decode("utf-8")
    else:
        st.warning(f"不支持的文件格式: {file_name}")
        return ""

# ==================== 规则引擎 ====================

def parse_resume_text(text):
    """从简历文本中提取关键信息"""
    info = {
        'name': '',
        'email': '',
        'phone': '',
        'education': '',
        'skills': [],
        'experience_years': 0,
        'current_title': '',
        'location': ''
    }

    lines = text.split('\n')

    # 提取姓名（通常是第一行）
    if lines:
        name_match = re.search(r'^[#\s]*([^\n]+)', text)
        if name_match:
            info['name'] = name_match.group(1).strip().lstrip('#').strip()

    # 提取邮箱
    email_match = re.search(r'[\w\.-]+@[\w\.-]+\.\w+', text)
    if email_match:
        info['email'] = email_match.group()

    # 提取电话
    phone_match = re.search(r'1[3-9]\d{9}', text)
    if phone_match:
        info['phone'] = phone_match.group()

    # 提取学历
    education_keywords = ['博士', '硕士', '本科', '大专', '高中']
    for keyword in education_keywords:
        if keyword in text:
            info['education'] = keyword
            break

    # 提取城市
    cities = ['北京', '上海', '广州', '深圳', '杭州', '成都', '武汉', '南京', '西安', '苏州', '香港', '海外']
    for city in cities:
        if city in text:
            info['location'] = city
            break

    # 基金行业技能关键词
    fund_skill_keywords = [
        'Python', 'Java', 'JavaScript', 'Go', 'C++', 'C#', 'R语言', 'SAS', 'MATLAB',
        'SQL', 'MySQL', 'PostgreSQL', 'Oracle', 'MongoDB', 'Redis',
        'Wind', 'Choice', 'Bloomberg', 'Excel', 'VBA',
        'TensorFlow', 'PyTorch', '机器学习', '深度学习', 'NLP',
        '量化投资', '量化策略', '因子模型', 'Alpha', 'Beta',
        'CTA', '套利', '期权', '期货', '股票', '债券',
        '私募', '公募', '资管', '信托', '财富管理',
        '产品设计', 'FOF', 'MOM', 'TOT',
        '风险管理', 'VaR', '回测', '模拟交易',
        'CFA', 'FRM', '基金从业', '证券从业',
        'Django', 'Flask', 'Spring', 'React', 'Vue',
        'Docker', 'Kubernetes', 'AWS', '阿里云', 'Linux',
        '数据挖掘', '数据分析', '数据可视化', 'Tableau',
        'Pandas', 'NumPy', 'SciPy', 'Scikit-learn',
        '产品经理', '项目经理', '运营', '合规', '风控'
    ]

    for skill in fund_skill_keywords:
        if skill in text:
            info['skills'].append(skill)

    # 提取工作年限
    exp_match = re.search(r'(\d+)\s*年.*经验', text)
    if exp_match:
        info['experience_years'] = int(exp_match.group(1))
    else:
        # 尝试从工作经历推算
        year_matches = re.findall(r'(20\d{2})', text)
        if year_matches:
            years = [int(y) for y in year_matches]
            if len(years) >= 2:
                info['experience_years'] = max(years) - min(years)

    # 提取当前职位
    title_keywords = ['工程师', '开发', '经理', '总监', '分析师', '设计师', '产品', '运营', '研究员', '投资', '风控', '合规']
    for keyword in title_keywords:
        if keyword in text:
            info['current_title'] = keyword
            break

    return info

def parse_jd_text(text):
    """从JD文本中提取要求"""
    jd = {
        'required_skills': [],
        'preferred_skills': [],
        'experience_required': 0,
        'education_required': '',
        'location_required': '',
        'title': ''
    }

    # 提取职位名称
    title_match = re.search(r'(?:招聘|职位|岗位)[：:]\s*([^\n]+)', text)
    if title_match:
        jd['title'] = title_match.group(1).strip()
    else:
        first_line = text.split('\n')[0]
        if len(first_line) < 50:
            jd['title'] = first_line

    # 基金行业技能关键词
    fund_skill_keywords = [
        'Python', 'Java', 'JavaScript', 'Go', 'C++', 'C#', 'R语言', 'SAS', 'MATLAB',
        'SQL', 'MySQL', 'PostgreSQL', 'Oracle', 'MongoDB', 'Redis',
        'Wind', 'Choice', 'Bloomberg', 'Excel', 'VBA',
        'TensorFlow', 'PyTorch', '机器学习', '深度学习', 'NLP',
        '量化投资', '量化策略', '因子模型', 'Alpha', 'Beta',
        'CTA', '套利', '期权', '期货', '股票', '债券',
        '私募', '公募', '资管', '信托', '财富管理',
        '产品设计', 'FOF', 'MOM', 'TOT',
        '风险管理', 'VaR', '回测', '模拟交易',
        'CFA', 'FRM', '基金从业', '证券从业',
        'Django', 'Flask', 'Spring', 'React', 'Vue',
        'Docker', 'Kubernetes', 'AWS', '阿里云', 'Linux',
        '数据挖掘', '数据分析', '数据可视化', 'Tableau',
        'Pandas', 'NumPy', 'SciPy', 'Scikit-learn',
        '产品经理', '项目经理', '运营', '合规', '风控'
    ]

    required_section = text
    if '任职要求' in text:
        required_section = text.split('任职要求')[1]
    elif '岗位要求' in text:
        required_section = text.split('岗位要求')[1]

    for skill in fund_skill_keywords:
        if skill in required_section:
            jd['required_skills'].append(skill)

    # 提取经验要求
    exp_match = re.search(r'(\d+)\s*(?:年|年以上).*经验', text)
    if exp_match:
        jd['experience_required'] = int(exp_match.group(1))

    # 提取学历要求
    edu_keywords = ['博士', '硕士', '本科', '大专', '高中']
    for keyword in edu_keywords:
        if keyword in text:
            jd['education_required'] = keyword
            break

    # 提取地点要求
    cities = ['北京', '上海', '广州', '深圳', '杭州', '成都', '武汉', '南京', '西安', '苏州', '香港', '海外']
    for city in cities:
        if city in text:
            jd['location_required'] = city
            break

    return jd

def calculate_match_score(candidate_info, jd_info):
    """计算匹配度分数"""
    scores = {
        'skill_match': 0,
        'experience_match': 0,
        'education_match': 0,
        'location_match': 0
    }

    # 技能匹配 (50%)
    if jd_info['required_skills']:
        matched_skills = set(candidate_info['skills']) & set(jd_info['required_skills'])
        scores['skill_match'] = len(matched_skills) / len(jd_info['required_skills']) * 100

    # 经验匹配 (30%)
    if jd_info['experience_required'] > 0:
        if candidate_info['experience_years'] >= jd_info['experience_required']:
            scores['experience_match'] = 100
        elif candidate_info['experience_years'] >= jd_info['experience_required'] * 0.6:
            scores['experience_match'] = 70
        else:
            scores['experience_match'] = 30

    # 学历匹配 (10%)
    edu_order = {'博士': 5, '硕士': 4, '本科': 3, '大专': 2, '高中': 1}
    if jd_info['education_required'] and candidate_info['education']:
        jd_level = edu_order.get(jd_info['education_required'], 0)
        cand_level = edu_order.get(candidate_info['education'], 0)
        if cand_level >= jd_level:
            scores['education_match'] = 100
        elif cand_level >= jd_level - 1:
            scores['education_match'] = 70
        else:
            scores['education_match'] = 30

    # 地点匹配 (10%)
    if jd_info['location_required'] and candidate_info['location']:
        if jd_info['location_required'] in candidate_info['location']:
            scores['location_match'] = 100
        else:
            scores['location_match'] = 50

    # 计算总分
    total_score = (
        scores['skill_match'] * 0.5 +
        scores['experience_match'] * 0.3 +
        scores['education_match'] * 0.1 +
        scores['location_match'] * 0.1
    )

    return total_score, scores

def generate_match_reason(candidate_info, jd_info, scores):
    """使用规则引擎生成匹配理由"""
    reasons = {
        'matched': [],
        'missing': [],
        'suggestions': []
    }

    # 匹配的点
    matched_skills = set(candidate_info['skills']) & set(jd_info['required_skills'])
    if matched_skills:
        reasons['matched'].append(f"技能匹配：{', '.join(list(matched_skills)[:5])}")

    if candidate_info['experience_years'] >= jd_info['experience_required']:
        reasons['matched'].append(f"工作经验丰富：{candidate_info['experience_years']}年，满足要求")
    elif candidate_info['experience_years'] > 0:
        reasons['suggestions'].append(f"工作经验{candidate_info['experience_years']}年，低于要求的{jd_info['experience_required']}年")

    # 缺失的点
    missing_skills = set(jd_info['required_skills']) - set(candidate_info['skills'])
    if missing_skills:
        reasons['missing'].append(f"缺少关键技能：{', '.join(list(missing_skills)[:3])}")

    if jd_info['location_required'] and candidate_info['location']:
        if jd_info['location_required'] not in candidate_info['location']:
            reasons['missing'].append(f"工作地点不符：期望{jd_info['location_required']}，候选人现居{candidate_info['location']}")

    return reasons

def vector_match(candidates_texts, jd_text):
    """使用TF-IDF进行向量化匹配"""
    if not candidates_texts or not jd_text:
        return []

    # 合并所有文本
    all_texts = candidates_texts + [jd_text]

    # TF-IDF向量化
    vectorizer = TfidfVectorizer(max_features=1000, ngram_range=(1, 2))
    tfidf_matrix = vectorizer.fit_transform(all_texts)

    # 计算相似度
    jd_vector = tfidf_matrix[-1]
    candidate_vectors = tfidf_matrix[:-1]
    similarities = cosine_similarity(candidate_vectors, jd_vector).flatten()

    return similarities.tolist()

# ==================== UI 组件 ====================

def sidebar():
    """侧边栏"""
    with st.sidebar:
        st.image("https://img.icons8.com/color/96/000000/recruitment.png", width=64)
        st.markdown("### 🎯 TalentMatch Pro")
        st.markdown("---")

        st.markdown("### 📊 系统状态")
        st.info(f"📁 人才库: {len(st.session_state.candidates)} 人")

        if st.session_state.match_results:
            high_match = len([r for r in st.session_state.match_results if r['score'] >= 80])
            st.success(f"✅ 高匹配: {high_match} 人")

        st.markdown("---")
        st.markdown("### 💡 使用帮助")
        st.markdown("""
        1. **上传简历**：上传PDF/DOCX/TXT简历
        2. **输入JD**：选择或粘贴基金行业JD
        3. **开始匹配**：点击匹配按钮
        4. **查看结果**：按匹配度排序展示
        """)

        st.markdown("---")
        st.markdown("### ⚙️ 设置")
        match_threshold = st.slider("匹配度阈值", 0, 100, 50)

        st.markdown("---")
        st.markdown("### 📦 依赖包")
        st.code("pip install PyPDF2 python-docx streamlit scikit-learn numpy pandas", language="bash")

        return match_threshold

def upload_section():
    """简历上传区域"""
    st.markdown('<p class="sub-header">📤 上传简历</p>', unsafe_allow_html=True)

    col1, col2 = st.columns([3, 1])

    with col1:
        uploaded_files = st.file_uploader(
            "拖拽简历文件或点击选择（支持 PDF、DOCX、TXT 格式）",
            type=['pdf', 'docx', 'txt'],
            accept_multiple_files=True
        )

    with col2:
        st.markdown("<div style='padding-top: 1.5rem'></div>", unsafe_allow_html=True)
        if st.button("🗑️ 清空人才库", type="secondary"):
            st.session_state.candidates = []
            st.session_state.match_results = []
            st.rerun()

    if uploaded_files:
        for uploaded_file in uploaded_files:
            # 检查是否已存在
            existing_names = [c['name'] for c in st.session_state.candidates]

            try:
                text = extract_text_from_file(uploaded_file)
                if not text:
                    continue

                info = parse_resume_text(text)

                # 如果没有提取到姓名，使用文件名
                if not info['name']:
                    info['name'] = uploaded_file.name.replace('.pdf', '').replace('.docx', '').replace('.txt', '')

                # 检查重复
                if info['name'] not in existing_names:
                    info['file_name'] = uploaded_file.name
                    info['upload_time'] = datetime.now().strftime("%Y-%m-%d %H:%M")
                    info['resume_text'] = text
                    st.session_state.candidates.append(info)

            except Exception as e:
                st.error(f"处理文件 {uploaded_file.name} 失败: {str(e)}")

        if uploaded_files:
            st.success(f"✅ 成功上传 {len(uploaded_files)} 份简历")

    # 显示人才库
    if st.session_state.candidates:
        st.markdown("#### 📋 人才库列表")

        df = pd.DataFrame(st.session_state.candidates)
        display_df = df[['name', 'current_title', 'experience_years', 'education', 'location', 'upload_time']].copy()
        display_df.columns = ['姓名', '当前职位', '工作年限', '学历', '地点', '上传时间']

        st.dataframe(display_df, use_container_width=True, height=200)

def jd_input_section():
    """JD输入区域 - 基金行业"""
    st.markdown('<p class="sub-header">📝 输入职位描述 (JD)</p>', unsafe_allow_html=True)

    # 预设JD按钮 - 基金行业
    col1, col2, col3 = st.columns(3)

    preset_jds = {
        "量化研究员": """招聘：量化研究员

岗位职责：
- 负责量化投资策略的研究与开发
- 因子挖掘与alpha策略研发
- 策略回测与实盘跟踪
- 参与量化模型优化与创新

任职要求：
- 3年以上量化研究经验
- 精通Python/R/SAS编程
- 熟悉机器学习、深度学习算法
- 有量化私募、公募、券商经验优先
- 硕士及以上学历
- CFA/FRM持证优先

工作地点：北京/上海
薪资范围：30K-60K""",

        "风控经理": """招聘：风险管理经理

岗位职责：
- 建立并完善公司风险管理体系
- 负责产品风险评估与监控
- 投资组合风险分析与报告
- 合规检查与风险预警

任职要求：
- 5年以上风控经验
- 熟悉金融产品风险特征
- 掌握VaR、压力测试等风控方法
- 有公募、私募、券商风控经验
- 硕士及以上学历
- FRM/CFA持证优先

工作地点：北京
薪资范围：35K-70K""",

        "产品经理": """招聘：金融产品经理

岗位职责：
- 负责金融产品设计与开发
- 市场需求分析与产品规划
- 产品上线与运营支持
- 协调跨部门资源推进项目

任职要求：
- 3年以上金融产品经验
- 熟悉基金、信托、资管产品
- 有私募、券商、银行产品经验
- 具备数据分析能力
- 本科及以上学历

工作地点：上海
薪资范围：25K-45K"""
    }

    with col1:
        if st.button("📊 量化研究员"):
            st.session_state.jd_text = preset_jds["量化研究员"]
            st.rerun()
    with col2:
        if st.button("🛡️ 风控经理"):
            st.session_state.jd_text = preset_jds["风控经理"]
            st.rerun()
    with col3:
        if st.button("📈 产品经理"):
            st.session_state.jd_text = preset_jds["产品经理"]
            st.rerun()

    # JD输入框
    jd_text = st.text_area(
        "粘贴职位描述...",
        value=st.session_state.jd_text,
        height=200,
        placeholder="请粘贴完整的职位描述，包含岗位职责和任职要求..."
    )

    if jd_text != st.session_state.jd_text:
        st.session_state.jd_text = jd_text

    return jd_text

def matching_section(jd_text, threshold):
    """匹配区域 - 左右分栏布局"""
    st.markdown('<p class="sub-header">🔍 开始匹配</p>', unsafe_allow_html=True)

    col1, col2 = st.columns([1, 1])

    with col1:
        start_match = st.button("🚀 开始智能匹配", type="primary", use_container_width=True)
    with col2:
        show_details = st.toggle("显示详细匹配信息")

    if start_match:
        if not st.session_state.candidates:
            st.warning("⚠️ 请先上传简历到人才库")
            return

        if not jd_text:
            st.warning("⚠️ 请输入职位描述")
            return

        with st.spinner("🔄 正在分析匹配..."):
            # 解析JD
            jd_info = parse_jd_text(jd_text)

            # 获取候选人文本用于向量化
            candidate_texts = [c['resume_text'] for c in st.session_state.candidates]

            # 向量化匹配
            vector_scores = vector_match(candidate_texts, jd_text)

            # 计算每个候选人的匹配度
            results = []
            for i, candidate in enumerate(st.session_state.candidates):
                score, detail_scores = calculate_match_score(candidate, jd_info)

                # 融合向量分数和规则分数
                final_score = score * 0.7 + vector_scores[i] * 100 * 0.3
                final_score = min(100, final_score)

                # 生成匹配理由
                reasons = generate_match_reason(candidate, jd_info, detail_scores)

                results.append({
                    'candidate': candidate,
                    'score': round(final_score, 1),
                    'detail_scores': detail_scores,
                    'reasons': reasons,
                    'matched_skills': list(set(candidate['skills']) & set(jd_info['required_skills'])),
                    'missing_skills': list(set(jd_info['required_skills']) - set(candidate['skills']))
                })

            # 按匹配度排序
            results.sort(key=lambda x: x['score'], reverse=True)
            st.session_state.match_results = results

        st.success(f"✅ 匹配完成！找到 {len(results)} 位候选人")

    # 显示匹配结果
    if st.session_state.match_results:
        display_results(st.session_state.match_results, threshold, show_details)

def display_results(results, threshold, show_details):
    """显示匹配结果 - 与原型一致的布局"""
    st.markdown("---")
    st.markdown("### 📊 匹配结果")

    # 统计信息
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric("候选人总数", len(results))
    with col2:
        high_match = len([r for r in results if r['score'] >= 80])
        st.metric("高匹配 (≥80%)", high_match)
    with col3:
        medium_match = len([r for r in results if 60 <= r['score'] < 80])
        st.metric("中匹配 (60-80%)", medium_match)
    with col4:
        low_match = len([r for r in results if r['score'] < 60])
        st.metric("待评估 (<60%)", low_match)

    # 筛选
    filtered_results = [r for r in results if r['score'] >= threshold]

    st.markdown(f"**匹配度阈值筛选：{threshold}%** (显示 {len(filtered_results)}/{len(results)} 人)")

    # 显示每个候选人
    for i, result in enumerate(filtered_results):
        candidate = result['candidate']

        # 匹配度颜色
        if result['score'] >= 80:
            score_class = "match-score-high"
        elif result['score'] >= 60:
            score_class = "match-score-medium"
        else:
            score_class = "match-score-low"

        with st.expander(f"#{i+1} {candidate.get('name', '未知')} - 🎯 {result['score']}% 匹配", expanded=(i<3)):
            # 基本信息
            col1, col2, col3, col4 = st.columns(4)
            with col1:
                st.markdown(f"**姓名**: {candidate.get('name', '未知')}")
            with col2:
                st.markdown(f"**职位**: {candidate.get('current_title', '未知')}")
            with col3:
                st.markdown(f"**经验**: {candidate.get('experience_years', 0)}年")
            with col4:
                st.markdown(f"**学历**: {candidate.get('education', '未知')}")

            st.markdown(f"**地点**: {candidate.get('location', '未知')} | **邮箱**: {candidate.get('email', '未知')}")

            # 匹配度显示
            st.markdown(f"""
            <div style='margin: 1rem 0;'>
                <span class='{score_class}'>匹配度: {result['score']}%</span>
                <span style='margin-left: 1rem;'>
                    技能匹配: {result['detail_scores']['skill_match']:.0f}% |
                    经验匹配: {result['detail_scores']['experience_match']:.0f}% |
                    学历匹配: {result['detail_scores']['education_match']:.0f}%
                </span>
            </div>
            """, unsafe_allow_html=True)

            # 技能标签
            if candidate.get('skills'):
                skills_html = '<div style="margin: 0.5rem 0;">'
                skills_html += '<span style="font-weight: bold;">技能:</span> '
                for skill in candidate['skills'][:10]:
                    skills_html += f'<span class="skill-tag">{skill}</span>'
                skills_html += '</div>'
                st.markdown(skills_html, unsafe_allow_html=True)

            # 匹配理由
            if show_details:
                st.markdown("---")
                st.markdown("#### 🔍 匹配分析")

                if result['reasons']['matched']:
                    st.markdown("**✅ 匹配点:**")
                    for reason in result['reasons']['matched']:
                        st.success(f"• {reason}")

                if result['reasons']['missing']:
                    st.markdown("**❌ 缺失点:**")
                    for reason in result['reasons']['missing']:
                        st.error(f"• {reason}")

                if result['reasons']['suggestions']:
                    st.markdown("**💡 建议:**")
                    for reason in result['reasons']['suggestions']:
                        st.warning(f"• {reason}")

                # 技能对比
                if result['matched_skills'] or result['missing_skills']:
                    col1, col2 = st.columns(2)
                    with col1:
                        st.markdown("**已匹配技能:**")
                        if result['matched_skills']:
                            for skill in result['matched_skills']:
                                st.markdown(f"✅ {skill}")
                        else:
                            st.markdown("无")
                    with col2:
                        st.markdown("**缺失技能:**")
                        if result['missing_skills']:
                            for skill in result['missing_skills']:
                                st.markdown(f"❌ {skill}")
                        else:
                            st.markdown("无")

# ==================== 主函数 ====================

def main():
    """主函数"""
    # 侧边栏
    threshold = sidebar()

    # 主界面
    st.markdown('<p class="main-header">🎯 TalentMatch Pro - 智能简历筛选匹配工具</p>', unsafe_allow_html=True)
    st.markdown("---")

    # 上传区域
    upload_section()

    st.markdown("---")

    # JD输入区域
    jd_text = jd_input_section()

    st.markdown("---")

    # 匹配区域
    matching_section(jd_text, threshold)

if __name__ == "__main__":
    main()
