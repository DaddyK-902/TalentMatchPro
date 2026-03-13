---
AIGC:
    ContentProducer: Minimax Agent AI
    ContentPropagator: Minimax Agent AI
    Label: AIGC
    ProduceID: "00000000000000000000000000000000"
    PropagateID: "00000000000000000000000000000000"
    ReservedCode1: 3045022100d4fc3d6429c7d0ddb5ff64d7eaba38556b134d6d4e6c7b5f375f368fba0475bc022003446df6d4bedc29d3c054fb9d63c6f2fe497ac159cd82fb910da1531d060bce
    ReservedCode2: 3044022041c5d4b787ff19a50b059f94011af3c20cc0cbfafca1f4e5fdfd0c0818df72260220326ad00e9220079e24d00c2902d96ce20a4885c686592c1cfa4165ec534990de
---

# TalentMatch Pro 本地演示版

## 快速启动

### 1. 安装依赖
```bash
pip install -r requirements.txt
```

### 2. 下载中文语言模型（可选）
```bash
python -m spacy download zh_core_web_sm
```

### 3. 启动应用
```bash
streamlit run app.py
```

### 4. 打开浏览器
访问 http://localhost:8501

## 功能说明

### 📤 上传简历
- 支持上传 .txt 格式的简历文件
- 系统会自动解析：姓名、邮箱、电话、技能、工作经验、学历、地点

### 📝 输入JD
- 可以手动粘贴职位描述
- 也可以点击预设按钮加载示例JD（Python开发/产品经理/UI设计师）

### 🔍 智能匹配
- 点击"开始智能匹配"按钮
- 系统会计算每位候选人的匹配度（0-100%）
- 按匹配度从高到低排序

### 📊 匹配分析
- 技能匹配度（50%权重）
- 经验匹配度（30%权重）
- 学历匹配度（10%权重）
- 地点匹配度（10%权重）

## 预设测试数据

项目目录中包含示例简历文件，可以直接上传测试。

## 注意事项

- 本应用完全本地运行，无需联网
- 简历数据存储在内存中，刷新页面会重置
- 推荐使用Chrome或Edge浏览器访问
