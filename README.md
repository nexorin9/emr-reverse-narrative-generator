# 病历逆向叙事生成器

从出院病历的结局倒推重写完整叙事，与原始正向病历对比，标记正向叙事时未标注但逆向叙事时浮现的遗漏线索。

## 功能特性

- **CLI批量分析**：支持CSV/JSON文件批量导入病历数据，支持进度条和彩色输出
- **Web实时查询**：基于FastAPI的RESTful API服务，支持单条和批量分析
- **时间线构建**：自动解析病历事件（入院、诊断、检验、医嘱、护理等）并构建标准化时间序列
- **逆向叙事生成**：基于LLM从结局倒推生成反事实叙事，支持自定义Prompt模板
- **差异分析引擎**：智能对比正向/逆向叙事，识别遗漏线索并归类（用药类、检验类、症状类等）
- **置信度评分**：量化遗漏线索的置信度分级（高/中/低），支持颜色标注
- **多格式导出**：支持JSON/HTML/Markdown格式报告导出
- **性能优化**：LRU缓存机制避免重复分析，支持批量处理进度追踪
- **Mock模式**：无需API Key即可体验完整功能（使用模拟数据）

## 技术栈

- Python 3.10+
- LangChain + OpenAI GPT（支持自定义base_url对接代理）
- FastAPI + Uvicorn
- Pydantic（数据验证）
- Vue.js 3 + Element Plus（前端界面）
- pytest（单元测试 + 集成测试）

## 安装

### 环境要求

- Python 3.10 或更高版本
- OpenAI API Key（如需使用真实LLM能力）

### 安装步骤

```bash
# 克隆项目
git clone <repository-url>
cd emr-reverse-narrative-generator

# 创建虚拟环境（推荐）
python -m venv venv
source venv/bin/activate  # Linux/Mac
# 或 venv\Scripts\activate  # Windows

# 安装依赖
pip install -r requirements.txt

# 配置环境变量
cp .env.example .env
# 编辑 .env 填入您的 OPENAI_API_KEY
```

## 快速开始（5分钟上手）

### 方式一：CLI批量分析（推荐先体验）

```bash
# 使用示例数据快速测试（无需配置API Key）
python -m src.cli --input data/sample_records.json --output ./reports --format json

# 查看分析报告
ls -la reports/
```

**CLI输出示例**：
```
═══════════════════════════════════════════════════════════════
                    病历逆向叙事分析报告
═══════════════════════════════════════════════════════════════
总计分析：5 条病历
成功：5 条
失败：0 条
平均置信度：0.82
═══════════════════════════════════════════════════════════════
```

### 方式二：Web服务

```bash
# 启动API服务
python -m uvicorn src.api:create_app --reload --host 0.0.0.0 --port 8000

# 访问接口文档
# 浏览器打开 http://localhost:8000/docs
```

### 方式三：Python API

```python
from src.analyzer import EMRAnalyzer

# 初始化分析器（mock模式，无需API Key）
analyzer = EMRAnalyzer(use_mock=True)

# 分析病历
report = analyzer.analyze_medical_record("""
入院时间：2024-01-15 09:30
主诉：胸闷、气短3天
现病史：患者3天前无明显诱因出现胸闷，伴大汗，含服硝酸甘油无效...
出院诊断：急性ST段抬高型心肌梗死
出院时间：2024-01-22 14:00
住院天数：7天
""")

# 输出结果
print(f"逆向叙事：{report.reverse_narrative.text}")
print(f"遗漏线索数量：{len(report.diff_results.omissions)}")
print(f"置信度：{report.reverse_narrative.confidence}")
```

## CLI使用详解

### 基本命令

```bash
# 单条病历分析（从标准输入）
echo "入院时间：2024-01-15..." | python -m src.cli --text-column text

# 从CSV文件批量分析
python -m src.cli --input data/sample_records.csv --output reports/ --text-column original_text

# 从JSON文件批量分析
python -m src.cli --input data/sample_records.json --output reports/ --format json
```

### 高级选项

```bash
# 指定API模型和参数
python -m src.cli --input data/sample_records.json --model gpt-4 --temperature 0.3

# 禁用缓存（每次都重新分析）
python -m src.cli --input data/sample_records.json --no-cache

# 显示详细输出
python -m src.cli --input data/sample_records.json --verbose

# 静默模式（只输出关键信息）
python -m src.cli --input data/sample_records.json --quiet

# 显示性能指标
python -m src.cli --input data/sample_records.json --show-metrics

# 控制缓存大小
python -m src.cli --input data/sample_records.json --cache-size 200
```

### CLI输出说明

```
╔══════════════════════════════════════════════════════════════╗
║           病历逆向叙事分析工具 v1.0                          ║
╚══════════════════════════════════════════════════════════════╝

正在分析: [████████████] 5/5 100%  耗时: 12.5s  预计剩余: 0.0s

═══════════════════════════════════════════════════════════════
                    分析摘要
═══════════════════════════════════════════════════════════════
  总计分析：5 条病历
  成功：5 条 (100%)
  失败：0 条 (0%)
  平均置信度：0.82

高置信度遗漏线索 (≥0.7)：
  ✓ MR20240001 - 血糖监测缺失 (置信度: 0.85)
  ✓ MR20240003 - 心肌酶复查缺失 (置信度: 0.91)

═══════════════════════════════════════════════════════════════
✓ 报告已保存至: reports/report_20240115_143022.json
✓ 报告已保存至: reports/report_20240115_143022.csv
```

## API调用示例

### 启动服务

```bash
python -m uvicorn src.api:create_app --reload --host 0.0.0.0 --port 8000
```

### 健康检查

```bash
curl http://localhost:8000/health
```

响应：
```json
{
  "status": "ok",
  "version": "1.0.0",
  "mock_mode": false
}
```

### 单条病历分析

```bash
curl -X POST http://localhost:8000/analyze \
  -H "Content-Type: application/json" \
  -d '{
    "text": "入院时间：2024-01-15 09:30\n主诉：胸闷3天\n出院诊断：急性心肌梗死\n出院时间：2024-01-22"
  }'
```

### 批量病历分析

```bash
curl -X POST http://localhost:8000/analyze/batch \
  -H "Content-Type: application/json" \
  -d '{
    "records": [
      {"text": "病历文本1..."},
      {"text": "病历文本2..."}
    ]
  }'
```

### 获取历史报告

```bash
# 列出所有报告
curl http://localhost:8000/reports

# 获取指定报告
curl http://localhost:8000/report/{report_id}
```

## Web界面说明

启动Web服务后，访问 `http://localhost:8000` 进入交互式Web界面：

```
┌─────────────────────────────────────────────────────────────┐
│                    病历逆向叙事分析                           │
├───────────────────────┬─────────────────────────────────────┤
│  病历输入              │  分析结果                           │
│  ┌─────────────────┐  │  ┌────────────────────────────────┐ │
│  │                  │  │  │ 患者信息卡片                   │ │
│  │  请输入病历文本... │  │  │ 入院/出院时间、诊断、科室     │ │
│  │                  │  │  ├────────────────────────────────┤ │
│  │                  │  │  │ 时间线视图                     │ │
│  │                  │  │  │ 横向滚动展示所有临床事件       │ │
│  │                  │  │  ├────────────────────────────────┤ │
│  │                  │  │  │ 逆向叙事                       │ │
│  │                  │  │  │ 从结局倒推的完整叙事文本       │ │
│  └─────────────────┘  │  ├────────────────────────────────┤ │
│                       │  │ 差异分析                       │ │
│  [开始分析] [清空]    │  │ 遗漏线索列表（高/中/低分级）   │ │
│                       │  └────────────────────────────────┘ │
└───────────────────────┴─────────────────────────────────────┘
```

**界面功能**：
- 左侧输入病历文本，右侧实时展示分析结果
- 时间线组件支持横向滚动查看所有事件
- 遗漏线索按置信度分级展示（红色=高，黄色=中，绿色=低）
- 支持展开/折叠各分析模块

## 输出报告格式

### JSON格式

```json
{
  "report_id": "uuid-string",
  "patient_id": "MR20240001",
  "admission_time": "2024-01-15T09:30:00",
  "discharge_time": "2024-01-22T14:00:00",
  "primary_diagnosis": "社区获得性肺炎",
  "timeline": {
    "events": [...],
    "phases": {"admission": [...], "inpatient": [...], "discharge": [...]}
  },
  "reverse_narrative": {
    "text": "患者因胸闷3天入院...",
    "confidence": 0.85,
    "evidence": ["入院时心电图ST段抬高", "心肌标志物升高"],
    "reasoning": ["基于出院诊断推断"]
  },
  "diff_results": {
    "omissions": [
      {
        "category": "检验类",
        "description": "血糖监测缺失",
        "confidence": 0.85,
        "level": "high",
        "location": "住院期间",
        "evidence": "逆向叙事中提到需监测血糖"
      }
    ]
  },
  "suggestions": ["建议补充血糖监测记录..."],
  "created_at": "2024-01-22T15:30:00"
}
```

### HTML格式

导出为带完整CSS样式的HTML文件，可直接浏览器打开，包含：
- 患者信息卡片
- 可视化时间线
- 逆向叙事文本
- 遗漏线索分析（颜色分级）
- 综合整改建议

### Markdown格式

```markdown
# 病历逆向叙事分析报告

## 患者信息
- 患者ID：MR20240001
- 入院时间：2024-01-15 09:30
- 出院时间：2024-01-22 14:00

## 逆向叙事
患者因胸闷3天入院...

## 遗漏线索

| 类别 | 描述 | 置信度 |
|------|------|--------|
| 检验类 | 血糖监测缺失 | 高(0.85) |
```

## 项目结构

```
emr-reverse-narrative-generator/
├── src/
│   ├── __init__.py          # 包入口
│   ├── models.py            # 数据模型定义
│   ├── parser.py            # 病历文本解析器
│   ├── timeline.py          # 时间线构建器
│   ├── reverse_narrative.py # 逆向叙事生成器
│   ├── diff_engine.py       # 差异分析引擎
│   ├── confidence.py        # 置信度评分
│   ├── analyzer.py          # 核心分析器（流程编排）
│   ├── prompts.py           # Prompt模板系统
│   ├── config.py            # 配置管理
│   ├── cache.py             # 缓存和性能优化
│   ├── cli.py               # 命令行工具
│   ├── api.py               # FastAPI Web服务
│   └── exporters/          # 报告导出器
│       ├── __init__.py
│       ├── base_exporter.py
│       ├── json_exporter.py
│       ├── html_exporter.py
│       └── markdown_exporter.py
├── tests/
│   ├── test_parser.py       # 解析器单元测试
│   ├── test_timeline.py     # 时间线单元测试
│   ├── test_diff_engine.py  # 差异引擎单元测试
│   ├── test_confidence.py   # 置信度单元测试
│   ├── test_analyzer.py     # 分析器单元测试
│   └── test_integration.py  # 集成测试
├── data/
│   ├── sample_records.json  # 示例病历数据
│   ├── sample_records.csv   # 示例CSV格式
│   └── README.md           # 数据格式说明
├── web/
│   ├── index.html           # Web界面入口
│   └── src/
│       ├── main.js          # Vue入口
│       ├── api.js           # API调用
│       ├── components/      # Vue组件
│       └── assets/          # 静态资源
├── README.md
├── requirements.txt
├── pyproject.toml
├── .env.example
└── .gitignore
```

## 使用场景

- **病案质控**：发现书写遗漏，提升病历质量
- **医疗安全**：识别潜在诊疗疏漏，保障患者安全
- **教学培训**：逆向思维训练，培养临床推理能力
- **研究分析**：探索诊疗路径合理性，优化临床流程
- **医保审核**：辅助核查诊疗完整性，支持申诉材料准备

## 常见问题FAQ

### Q: 没有OpenAI API Key能使用吗？

可以。项目内置Mock模式，使用模拟数据完成完整分析流程。初始化分析器时设置 `use_mock=True` 即可。

### Q: 如何处理敏感病历数据？

所有分析均在本地执行，数据不会上传到外部服务器。建议：
1. 使用 `.env` 配置API Key，不要硬编码
2. 生产环境建议部署在内部网络
3. 导出的报告请注意保密处理

### Q: 支持哪些病历格式？

当前支持：
- 自由文本格式（结构化程度较低的病历文本）
- JSON格式（包含 `original_text` 字段）
- CSV格式（包含文本列）

### Q: 如何提高分析准确性？

1. 病历文本尽量完整（包含入院记录、出院小结）
2. 包含明确的诊断和结局信息
3. 使用GPT-4模型比GPT-3.5效果更好
4. 调整temperature参数（推荐0.3-0.5）

### Q: 批量分析时如何提高速度？

1. 使用 `--cache-size` 参数增加缓存大小
2. 相同病历不要重复提交分析
3. GPT-4比GPT-3.5速度更慢但质量更高

### Q: API服务如何部署到生产环境？

```bash
# 使用gunicorn替代uvicorn
pip install gunicorn
gunicorn -w 4 -k uvicorn.workers.UvicornWorker src.api:create_app

# 或使用Docker容器化部署
```

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8qaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
