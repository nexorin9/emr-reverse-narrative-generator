# 示例数据说明

本目录包含用于测试和演示病历逆向叙事生成器的脱敏示例数据。

## 文件说明

| 文件名 | 说明 |
|--------|------|
| `sample_records.json` | JSON格式示例病历（完整结构，含events数组） |
| `sample_records.csv` | CSV格式示例病历（简化格式，仅含元信息） |

## 数据格式

### JSON格式 (sample_records.json)

每条病历包含以下字段：

```json
{
  "patient_id": "MR20240001",           // 患者ID（脱敏）
  "admission_time": "2024-03-15T09:30:00",  // 入院时间
  "discharge_time": "2024-03-22T10:00:00",  // 出院时间
  "diagnosis": "社区获得性肺炎（右肺下叶）",  // 主要诊断
  "secondary_diagnoses": ["2型糖尿病", "高血压病2级（高危）"],  // 次要诊断
  "department": "呼吸内科",               // 科室
  "discharge_outcome": "好转",            // 出院结局（治愈/好转/未愈/死亡）
  "original_text": "...",                 // 原始病历文本（完整入院记录、病程记录、出院小结等）
  "events": [                              // 临床事件数组
    {
      "event_type": "入院",               // 事件类型
      "timestamp": "2024-03-15T09:30:00", // 事件时间
      "description": "...",                // 事件描述
      "source": "电子病历",               // 来源系统
      "content": "...",                   // 详细内容
      "actor": null,                      // 执行人
      "tags": ["入院", "肺炎待排"]        // 标签
    }
  ]
}
```

### CSV格式 (sample_records.csv)

CSV文件包含病历的基本信息，适合批量导入分析：

| 字段 | 说明 |
|------|------|
| patient_id | 患者ID |
| admission_time | 入院时间（ISO格式） |
| discharge_time | 出院时间（ISO格式） |
| diagnosis | 主要诊断 |
| secondary_diagnoses | 次要诊断（逗号分隔） |
| department | 科室 |
| discharge_outcome | 出院结局 |

**注意**：CSV格式不含 `original_text` 和 `events` 字段，如需完整分析请使用JSON格式。

## 示例病历概览

| 病历ID | 科室 | 主要诊断 | 特点 |
|--------|------|----------|------|
| MR20240001 | 呼吸内科 | 社区获得性肺炎 | 抗感染治疗，有发热波动 |
| MR20240002 | 普外科 | 急性阑尾炎（化脓性） | 急诊手术，腹腔镜切除 |
| MR20240003 | 急诊科 | 急性ST段抬高型心肌梗死 | 急诊PCI支架置入，高危抢救 |
| MR20240004 | 消化内科 | 胃溃疡伴出血 | 抗HP治疗，黑便入院 |
| MR20240005 | 肝胆外科 | 胆囊结石伴急性胆囊炎 | 腹腔镜胆囊切除 |

## 遗漏线索设计

示例数据中**故意包含**以下可在逆向叙事中检测到的遗漏线索：

### 病历1（肺炎）
- 入院时血糖偏高（8.6mmol/L），但病程记录中**未记录**血糖监测情况
- 抗感染治疗后发热下降，但**未记录**复查降钙素原的变化

### 病历2（阑尾炎）
- 术后第一天禁食，但**未记录**补液量及电解质监测情况
- 术后恢复过程**缺少**下地活动时间的记录

### 病历3（心梗）
- 入院后至PCI前**缺少**胸痛缓解时间的记录
- 术后双肺湿啰音**未记录**后续变化情况

### 病历4（胃溃疡）
- 出血后Hb从82g/L升至85g/L，但**未记录**是否进行了输血评估
- 抗HP治疗**缺少**复查呼气试验的计划

### 病历5（胆囊炎）
- 入院时皮肤巩膜黄染，但**未记录**后续黄疸消退情况
- 胆总管扩张**未记录**是否进行了进一步影像学检查（如MRCP）

## 使用方法

### CLI批量分析

```bash
# 使用JSON文件
python -m src.cli --input data/sample_records.json --output results/ --format json

# 使用CSV文件
python -m src.cli --input data/sample_records.csv --output results/ --format csv --text-column diagnosis
```

### Python代码调用

```python
import json
from src.analyzer import EMRAnalyzer

# 加载示例数据
with open('data/sample_records.json', 'r', encoding='utf-8') as f:
    records = json.load(f)

# 分析单条病历
analyzer = EMRAnalyzer(use_mock=True)
report = analyzer.analyze_medical_record(records[0]['original_text'])
print(report)
```

## 免责声明

本数据为**脱敏示例数据**，仅供测试和学习使用：
- 所有患者信息（姓名、ID、住院号等）均为虚构
- 诊断、治疗方案、药物剂量等已做简化处理
- 不能作为任何医疗决策的依据