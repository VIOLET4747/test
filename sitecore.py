#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""共享数据、数据库与模板渲染工具。"""

import html
import sqlite3
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
TEMPLATE_DIR = BASE_DIR / "templates"
STATIC_DIR = BASE_DIR / "static"
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "site.db"

SITE_NAME = "泓远智联"
SITE_DESC = "泓远智联是工业智能平台与解决方案提供商，以工业物联网、边缘计算与工业 AI 帮助制造企业连接设备、打通数据、优化生产。"

NAV_ITEMS = [
    ("home", "首页", "/"),
    ("solutions", "解决方案", "/solutions"),
    ("news", "新闻中心", "/news"),
    ("about", "关于我们", "/about"),
    ("contact", "联系我们", "/contact"),
]

CATEGORIES = ["公司动态", "产品发布", "行业洞察"]

NEWS_DATA = [
    {
        "id": 1,
        "title": "泓远智联完成 C 轮融资，加速工业 AI 平台研发",
        "category": "公司动态",
        "published_at": "2026-11-18",
        "summary": "本轮融资将主要用于工业大模型、边缘智能与行业应用生态建设，进一步降低制造企业使用工业 AI 的门槛。",
        "cover": "teal",
        "content": """
<p class="article-lead">近日，泓远智联宣布完成数亿元人民币 C 轮融资。本轮融资由产业资本与长期基金联合投资，老股东持续跟投。资金将主要用于工业大模型、边缘智能产品研发以及行业应用生态建设。</p>
<p>泓远智联成立于 2012 年，总部位于上海张江，是一家面向制造业的工业智能平台与解决方案提供商。公司以工业物联网平台为底座，向汽车零部件、装备制造、电子组装、新能源等行业提供智能工厂、设备预测性维护与能源管理服务。</p>
<h2>让工业 AI 回到现场</h2>
<p>“工业智能不是把通用模型搬到工厂，而是让模型理解现场。”泓远智联创始人兼 CEO 在内部信中表示。过去三年，公司持续把算法能力下沉到边缘侧，在产线旁完成数据清洗、特征提取与实时推理，减少对云端带宽和时延的依赖。</p>
<blockquote>未来五年，每一家制造企业都会拥有自己的工业数据底座。我们希望成为那个底座，而不是又一个孤立的软件系统。</blockquote>
<p>本轮融资后，公司将重点投入三个方向：</p>
<ul>
<li><strong>工业大模型：</strong>面向设备运维、工艺优化与质量分析，构建可解释、可追溯的行业模型；</li>
<li><strong>边缘智能：</strong>升级 HY-Edge 产品线，支持更多工业协议与国产化芯片平台；</li>
<li><strong>生态建设：</strong>开放平台能力，与系统集成商、设备厂商共同交付行业方案。</li>
</ul>
<h2>持续深耕制造现场</h2>
<p>目前，泓远智联已服务超过 600 家制造企业，平台接入设备超过 240 万台，覆盖 20 余个细分行业。公司表示，本轮融资不会改变以客户价值为核心的经营节奏，接下来将继续把资源投向产品与交付。</p>
<p>关于本轮融资的更多信息，将于近期在产品发布会上进一步披露。</p>
""",
    },
    {
        "id": 2,
        "title": "与华东汽车零部件集团签署智能工厂深化合作协议",
        "category": "公司动态",
        "published_at": "2026-10-30",
        "summary": "双方将在既有合作基础上，围绕产线数字孪生、质量追溯与设备预测性维护展开更深层次的联合建设。",
        "cover": "navy",
        "content": """
<p class="article-lead">10 月 28 日，泓远智联与华东汽车零部件集团在苏州签署智能工厂深化合作协议。双方将在既有设备联网项目的基础上，进一步推进产线数字孪生、全流程质量追溯与关键设备预测性维护。</p>
<p>华东汽车零部件集团是国内领先的汽车精密零部件制造企业，在华东、华南布局 12 座工厂。2024 年起，集团与泓远智联合作建设统一工业物联网平台，逐步替换各工厂分散的设备监控系统。</p>
<h2>从单点联网到全局优化</h2>
<p>本次深化合作将聚焦三个场景：一是以订单为主线打通计划、生产、质量与设备数据；二是针对压铸、机加与装配关键工序建立数字孪生模型；三是通过振动与温度特征分析，提前识别主轴、轴承等关键部件的异常趋势。</p>
<blockquote>我们不需要一个大而全的系统，而需要一个真正能在车间跑起来、并且持续进化的平台。</blockquote>
<p>项目一期预计于 2027 年第一季度上线，覆盖集团位于苏州与合肥的两座标杆工厂，后续将逐步推广至全部生产基地。</p>
<p>泓远智联交付负责人表示，团队将采用“联合项目组 + 现场驻点”的方式推进实施，确保业务、工艺与 IT 团队在同一张图上协作。</p>
""",
    },
    {
        "id": 3,
        "title": "新一代 HY-Edge 边缘计算网关正式发布",
        "category": "产品发布",
        "published_at": "2026-10-12",
        "summary": "面向高可靠工业现场，HY-Edge X5 提供更强的协议兼容、本地推理与断网续传能力，已开放首批测试申请。",
        "cover": "steel",
        "content": """
<p class="article-lead">10 月 12 日，泓远智联正式发布新一代 HY-Edge X5 边缘计算网关。产品面向高可靠、强实时、多协议的工业现场，在算力、协议兼容性与本地自治能力上进行了全面升级。</p>
<p>HY-Edge X5 采用无风扇工业级设计，支持 -20℃ 至 70℃ 宽温运行，内置多核边缘处理器与独立 NPU，可在本地完成数据清洗、特征提取和轻量模型推理。</p>
<h2>为复杂现场而生</h2>
<p>新网关支持 Modbus、OPC UA、Profinet、EtherNet/IP 等主流工业协议，并提供灵活的协议插件机制。针对老旧设备，X5 可通过 IO 采集与协议转换模块完成低侵入式接入。</p>
<ul>
<li>支持 2000 点/秒高频采集与毫秒级时间戳对齐；</li>
<li>内置断网续传与本地缓存，网络恢复后自动补传；</li>
<li>提供安全启动、设备身份认证与加密通信；</li>
<li>支持容器化部署，便于客户运行自有算法。</li>
</ul>
<p>在部分试点项目中，HY-Edge X5 将现场异常识别时延从分钟级降低到 800 毫秒以内，帮助客户在质量波动发生前完成干预。</p>
<h2>首批测试计划</h2>
<p>HY-Edge X5 将于 11 月起面向既有客户开放首批测试申请。公司同步发布迁移工具，支持上一代网关配置一键导入。</p>
""",
    },
    {
        "id": 4,
        "title": "从“看得见”到“算得准”：工业 AI 落地的三个关键阶段",
        "category": "行业洞察",
        "published_at": "2026-09-25",
        "summary": "工业 AI 的价值不在演示，而在稳定运行。我们把过去十年的项目经验，总结为数据、模型与业务闭环三个阶段。",
        "cover": "navy",
        "content": """
<p class="article-lead">过去两年，工业 AI 从概念验证走向规模化落地。但在真实工厂里，项目失败的原因往往不是算法不够先进，而是数据不可用、模型不可解释、业务不闭环。结合数百个项目的实践，我们将其归纳为三个阶段。</p>
<h2>第一阶段：让数据“看得见”</h2>
<p>设备联网是起点，却不是终点。很多企业完成了设备接入，却发现数据质量无法支撑分析：时间戳不统一、工况缺失、异常值混入。这个阶段最重要的不是增加传感器，而是建立统一的数据标准与治理机制。</p>
<h2>第二阶段：让模型“算得准”</h2>
<p>工业场景的数据量往往有限，且工况变化频繁。通用大模型擅长理解文本，却不一定理解一台压铸机的温度曲线。有效的做法是将工艺知识、机理模型与数据模型结合，并在边缘侧持续校准。</p>
<blockquote>模型的效果不是一次训练决定的，而是在现场一次次反馈中长出来的。</blockquote>
<h2>第三阶段：让业务“用得上”</h2>
<p>一个预测性维护模型如果只输出“异常概率 0.87”，对班组没有意义。它需要告诉现场：哪台设备、哪个部件、还有多少时间、建议做什么。把模型结果嵌入工单、点检和备件流程，价值才会真正发生。</p>
<p>工业 AI 是一场长跑。对企业而言，选择合适的场景、建立跨部门协作机制，比追逐最新的模型更重要。</p>
""",
    },
    {
        "id": 5,
        "title": "泓远智联入选上海市“专精特新”中小企业名单",
        "category": "公司动态",
        "published_at": "2026-08-19",
        "summary": "公司在工业物联网平台、边缘计算与行业算法方向的持续投入获得认可，将继续加大研发与场景创新力度。",
        "cover": "steel",
        "content": """
<p class="article-lead">近日，上海市经济和信息化委员会公布新一批“专精特新”中小企业名单，泓远智联凭借在工业物联网与边缘智能领域的技术积累与场景落地能力入选。</p>
<p>“专精特新”重点考察企业在专业化、精细化、特色化与创新能力方面的表现。泓远智联长期聚焦制造业数字化，已形成从边缘网关、工业物联网平台到行业应用的产品体系。</p>
<h2>把研发投入变成现场能力</h2>
<p>截至 2026 年 6 月，公司研发人员占比超过 45%，累计获得发明专利与软件著作权 120 余项。核心产品已在汽车零部件、装备制造、电子组装等领域实现规模化应用。</p>
<p>公司负责人表示，入选“专精特新”是对团队长期主义的肯定。未来，泓远智联将继续围绕工业现场的真实问题打磨产品，与客户和合作伙伴共同推进制造业高质量发展。</p>
""",
    },
    {
        "id": 6,
        "title": "工业数据安全的五个实践建议",
        "category": "行业洞察",
        "published_at": "2026-07-08",
        "summary": "设备联网之后，数据安全成为不可回避的课题。从资产盘点、最小权限到边缘防护，我们整理了五条可落地的建议。",
        "cover": "teal",
        "content": """
<p class="article-lead">工业数据连接了设备、工艺与经营信息，一旦泄露或被篡改，影响可能从信息层面延伸到生产安全。结合项目实践，我们整理了五条可落地的建议。</p>
<h2>一、先完成工业资产盘点</h2>
<p>不知道有哪些设备、哪些系统、哪些账号，就谈不上防护。建议以产线为单位建立资产台账，记录设备型号、固件版本、网络位置、责任人及数据流向。</p>
<h2>二、网络分区与最小权限</h2>
<p>将 OT 网络与 IT 网络分区管理，按业务需要设置单向或受控的数据通道。对平台账号实行最小权限与定期复核，避免共享账号和长期有效的凭据。</p>
<h2>三、把安全能力下沉到边缘</h2>
<p>在网关侧完成设备身份认证、通信加密与固件完整性校验，减少数据在链路上的暴露面。对关键指令增加审计与二次确认。</p>
<h2>四、建立数据分级与脱敏机制</h2>
<p>按敏感程度对工艺参数、质量数据与人员信息分级，明确采集、存储、使用与销毁规则。对外提供数据时优先使用脱敏或聚合结果。</p>
<h2>五、让安全成为交付的一部分</h2>
<p>在项目立项、设计、上线与运维各阶段设置安全检查点，把安全要求写进验收标准。定期开展演练，确保异常发生时能够快速定位与恢复。</p>
""",
    },
]

USERS_DATA = [
    (1, "admin", "$2b$12$K7x9Qm2vR4sL0pWc8nT6uO3yH5jB1gF9dA2eS4rC6vN8mQ0xZ", "admin@horizon-iiot.com", "系统管理员"),
    (2, "ops_lead", "$2b$12$P3n8Lq5wT1vB7mC0xR6zK9uJ2hG4fD8sA5eQ1yN7bV3cM6kX0p", "ops@horizon-iiot.com", "运维负责人"),
    (3, "demo", "$2b$12$D1s4Fg7hJ0kL3mN6pQ9rS2tV5wX8yZ1aB4cE7fH0jK3lM6nP9q", "demo@horizon-iiot.com", "演示账号"),
]

# 客户服务中心（门户）成员。密码只保存 PBKDF2-SHA256 哈希，
# 演示账号的初始密码见控制台「题解与配置」页，不在代码与 README 中明文出现。
# 字段：id, username, display_name, email, department, role, salt, password_hash,
#       iterations, created_at
MEMBERS_DATA = [
    (1, "admin", "系统管理员", "admin@horizon-iiot.com", "平台运营部", "admin",
     "a1b2c3d4e5f60718293a4b5c6d7e8f90",
     "fc5fbc7ff2c526c1ff7c078d8295fd2846902fe3a5ea1acfa38684c2a65a04fd", 120000, "2024-03-12"),
    (2, "zhangwei", "张伟", "zhangwei@huadong-fan.com", "华东风机制造 · 设备部", "user",
     "0f1e2d3c4b5a69788796a5b4c3d2e1f0",
     "4554c544d7234e939a9885e382b485ff3ff406cdd3cdb2df0c1faaf83e4fac27", 120000, "2025-04-08"),
    (3, "liuyang", "刘洋", "liuyang@jinggong-mc.com", "精工机械 · 信息中心", "user",
     "11223344556677889900112233445566",
     "92099ffa953f22cfa4f4c0db69a4859c58482456054ecd7642f6a387c7fc27cc", 120000, "2025-06-21"),
    (4, "chenjing", "陈静", "chenjing@lanhai-mat.com", "蓝海新材 · 生产运营", "user",
     "aabbccddeeff00112233445566778899",
     "580797a00f2ea550d3db03e86e9d764309a8d8451486cafb580c4d6b3282321d", 120000, "2025-09-02"),
    (5, "wangfang", "王芳", "wangfang@hengxin-ele.com", "恒信电子 · 工艺工程", "user",
     "5a5a5a5a6b6b6b6b7c7c7c7c8d8d8d8d",
     "ad54aded05eeaab7db6deda642247469bc83971f7f233339712811fc4e568fb4", 120000, "2026-01-15"),
    (6, "sunlei", "孙磊", "sunlei@yuanda-eq.com", "远大装备 · 设备管理", "user",
     "9f8e7d6c5b4a39281706f5e4d3c2b1a0",
     "c4c08626537d0112b9b00f10bb285db834ee6f3fa49494350ee9e8734b05bc07", 120000, "2026-03-04"),
]

# 门户工单。字段：id, member_id, code, title, category, status, priority, updated_at, summary
TICKETS_DATA = [
    (1, 2, "T-20261118-014", "HY-Edge X5 网关夜间频繁离线", "设备接入", "处理中", "高",
     "2026-11-29 09:42", "苏州二厂 3 号线网关自 11 月 27 日起每 2 小时离线一次，已采集日志等待研发确认。"),
    (2, 2, "T-20261103-008", "产线数字孪生点位与实际节拍偏差", "平台配置", "待处理", "中",
     "2026-11-26 16:05", "孪生看板显示节拍 42s，现场实测 46s，怀疑采集周期配置不一致。"),
    (3, 3, "T-20261027-031", "OPC UA 采集器证书即将到期", "证书与安全", "处理中", "中",
     "2026-11-27 11:18", "采集器证书 12 月 20 日到期，申请协助完成更换与回滚演练。"),
    (4, 3, "T-20260915-002", "质量追溯报表导出超时", "报表与导出", "已解决", "低",
     "2026-11-12 14:30", "单月数据导出超过 60 秒，已升级报表服务实例并补充索引。"),
    (5, 4, "T-20261120-006", "能耗分项计量缺少空压机回路", "能源管理", "待处理", "中",
     "2026-11-25 08:55", "空压机回路未接入分项计量，需要补充电表点位与网关通道。"),
    (6, 4, "T-20261009-017", "碳排核算因子版本需要更新", "能源管理", "已解决", "低",
     "2026-11-08 17:20", "已按 2026 版区域电网因子更新核算模板并重新出具报告。"),
    (7, 5, "T-20261122-021", "SMT 贴片机振动告警误报", "预测性维护", "处理中", "高",
     "2026-11-28 20:11", "夜间停机时段仍触发振动告警，需调整工况过滤阈值。"),
    (8, 5, "T-20261101-011", "新增 2 条产线的设备档案导入", "设备接入", "已解决", "低",
     "2026-11-14 10:02", "批量导入 218 台设备档案，已完成编码映射与责任人绑定。"),
    (9, 6, "T-20261124-009", "备件库存与工单联动异常", "平台配置", "待处理", "中",
     "2026-11-27 15:40", "工单关闭后备件未自动扣减，需要排查库存服务回调。"),
]

# 门户接入设备。字段：id, member_id, name, model, site, status, online_at
ASSETS_DATA = [
    (1, 2, "HY-Edge X5 边缘网关", "HEX5-2026-0913", "苏州二厂 3 号线", "在线", "2026-05-18"),
    (2, 2, "HY-Edge X5 边缘网关", "HEX5-2026-0914", "苏州二厂 4 号线", "离线", "2026-05-18"),
    (3, 3, "HY-Collector 采集器", "HCOL-2025-3381", "宁波精工 1 号车间", "在线", "2025-08-09"),
    (4, 4, "HY-Meter 能耗采集终端", "HMTR-2026-1042", "蓝海新材 一期配电房", "在线", "2026-02-27"),
    (5, 5, "HY-Vibe 振动监测节点", "HVIB-2026-0771", "恒信电子 SMT 车间", "在线", "2026-04-16"),
    (6, 6, "HY-Edge X5 边缘网关", "HEX5-2026-1206", "远大装备 总装车间", "在线", "2026-06-30"),
]

ICONS = {
    "factory": """
<svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
  <path d="M6 40V21l10 5v-5l10 5V14h6l2 26H6Z"/><path d="M12 40V31h6v9M30 22h9v18M33 28h3M33 33h3"/>
  <path d="M9 12h6M12 9v6"/>
</svg>""",
    "platform": """
<svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
  <rect x="7" y="8" width="15" height="12" rx="2"/><rect x="27" y="28" width="14" height="12" rx="2"/>
  <path d="M14.5 20v9h19M22 34h5M33 20h8v8M22 14h11v6"/>
</svg>""",
    "energy": """
<svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
  <path d="M26 5 12 28h9l-3 15 16-25h-9l1-13Z"/><path d="M7 40h8M36 9h5M38 40h4"/>
</svg>""",
    "maintenance": """
<svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
  <path d="M8 36a18 18 0 1 1 32 0"/><path d="M24 36 34 22"/><circle cx="24" cy="36" r="3"/>
  <path d="M12 30h4M32 30h4M24 12v4"/>
</svg>""",
}

SOLUTIONS = [
    {
        "slug": "factory",
        "icon": "factory",
        "title": "智能工厂",
        "en": "INTELLIGENT FACTORY",
        "desc": "以订单为主线，打通计划、生产、质量与设备数据，让管理者实时掌握现场，让一线人员更快做出正确决策。",
        "points": ["产线数字孪生", "全流程质量追溯", "轻量化 MES", "Andon 异常闭环"],
        "scene": "汽车零部件 · 装备制造 · 电子组装",
        "metric": "平均 OEE 提升 6.3%",
    },
    {
        "slug": "iiot",
        "icon": "platform",
        "title": "工业物联网平台",
        "en": "IIOT PLATFORM",
        "desc": "统一接入多品牌、多协议设备，构建实时数据底座，为上层应用提供稳定、可治理、可扩展的数据服务。",
        "points": ["全域设备接入", "工业协议解析", "边缘计算", "数据资产治理"],
        "scene": "多工厂集团 · 设备厂商 · 产业园区",
        "metric": "支持 200+ 工业协议",
    },
    {
        "slug": "energy",
        "icon": "energy",
        "title": "能源与碳管理",
        "en": "ENERGY & CARBON",
        "desc": "从重点用能设备到园区级能耗，建立可计量、可分析、可优化的能源管理体系，支撑绿色工厂建设。",
        "points": ["能耗实时监测", "峰谷优化调度", "碳排核算", "节能效果评估"],
        "scene": "高耗能园区 · 新材料 · 食品饮料",
        "metric": "综合能耗平均下降 12.6%",
    },
    {
        "slug": "maintenance",
        "icon": "maintenance",
        "title": "设备预测性维护",
        "en": "PREDICTIVE MAINTENANCE",
        "desc": "融合振动、温度与工况数据，识别关键设备早期异常，把被动抢修变为有计划、有依据的主动维护。",
        "points": ["关键机组监测", "故障趋势预警", "备件策略优化", "维修知识沉淀"],
        "scene": "旋转设备 · 关键机组 · 连续生产",
        "metric": "非计划停机减少 41%",
    },
]

SCHEMA = """
CREATE TABLE IF NOT EXISTS news (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    category TEXT NOT NULL,
    published_at TEXT NOT NULL,
    summary TEXT NOT NULL,
    content TEXT NOT NULL,
    cover TEXT NOT NULL DEFAULT 'navy'
);

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    email TEXT NOT NULL,
    role TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY,
    username TEXT NOT NULL UNIQUE,
    display_name TEXT NOT NULL,
    email TEXT NOT NULL,
    department TEXT NOT NULL,
    role TEXT NOT NULL,
    salt TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    iterations INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'active'
);

CREATE TABLE IF NOT EXISTS tickets (
    id INTEGER PRIMARY KEY,
    member_id INTEGER NOT NULL,
    code TEXT NOT NULL,
    title TEXT NOT NULL,
    category TEXT NOT NULL,
    status TEXT NOT NULL,
    priority TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    summary TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS assets (
    id INTEGER PRIMARY KEY,
    member_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    model TEXT NOT NULL,
    site TEXT NOT NULL,
    status TEXT NOT NULL,
    online_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS uploads (
    id INTEGER PRIMARY KEY,
    member_id INTEGER NOT NULL,
    filename TEXT NOT NULL,
    stored_name TEXT NOT NULL,
    content_type TEXT NOT NULL,
    size INTEGER NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY,
    actor TEXT NOT NULL,
    action TEXT NOT NULL,
    detail TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


def get_db():
    conn = sqlite3.connect(str(DB_PATH), timeout=5)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = get_db()
    try:
        conn.executescript(SCHEMA)
        count = conn.execute("SELECT COUNT(*) FROM news").fetchone()[0]
        if count == 0:
            for item in NEWS_DATA:
                conn.execute(
                    "INSERT INTO news (id, title, category, published_at, summary, content, cover) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        item["id"],
                        item["title"],
                        item["category"],
                        item["published_at"],
                        item["summary"],
                        item["content"].strip(),
                        item["cover"],
                    ),
                )
        user_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        if user_count == 0:
            conn.executemany(
                "INSERT INTO users (id, username, password_hash, email, role) VALUES (?, ?, ?, ?, ?)",
                USERS_DATA,
            )
        member_count = conn.execute("SELECT COUNT(*) FROM members").fetchone()[0]
        if member_count == 0:
            conn.executemany(
                "INSERT INTO members (id, username, display_name, email, department, role, salt, "
                "password_hash, iterations, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                MEMBERS_DATA,
            )
        ticket_count = conn.execute("SELECT COUNT(*) FROM tickets").fetchone()[0]
        if ticket_count == 0:
            conn.executemany(
                "INSERT INTO tickets (id, member_id, code, title, category, status, priority, "
                "updated_at, summary) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                TICKETS_DATA,
            )
        asset_count = conn.execute("SELECT COUNT(*) FROM assets").fetchone()[0]
        if asset_count == 0:
            conn.executemany(
                "INSERT INTO assets (id, member_id, name, model, site, status, online_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                ASSETS_DATA,
            )
        # 旧库补列：members.status（active / disabled）
        member_columns = {row[1] for row in conn.execute("PRAGMA table_info(members)")}
        if "status" not in member_columns:
            conn.execute("ALTER TABLE members ADD COLUMN status TEXT NOT NULL DEFAULT 'active'")
        conn.commit()
    finally:
        conn.close()


def site_announcement():
    """全站公告：由运营后台写入 settings 表，展示在官网顶部。"""
    try:
        conn = get_db()
        try:
            row = conn.execute("SELECT value FROM settings WHERE key = 'announcement'").fetchone()
        finally:
            conn.close()
    except sqlite3.Error:
        return ""
    return str(row["value"]) if row and row["value"] else ""


def render_page(template, *, title, description=SITE_DESC, active="", body_class="", **context):
    path = template if isinstance(template, Path) else TEMPLATE_DIR / template
    text = path.read_text(encoding="utf-8")
    for key, value in context.items():
        text = text.replace("{{" + key + "}}", str(value))
    nav_classes = {}
    for key, _label, _href in NAV_ITEMS:
        nav_classes["nav_" + key] = " is-active" if key == active else ""
    notice = site_announcement()
    return render_base(
        content=text,
        title=html.escape(title),
        description=html.escape(description),
        body_class=body_class,
        year=datetime.now().year,
        announcement=('<div class="site-notice"><span>公告</span>%s</div>' % html.escape(notice))
        if notice
        else "",
        **nav_classes,
    )


def render_base(**context):
    text = (TEMPLATE_DIR / "base.html").read_text(encoding="utf-8")
    for key, value in context.items():
        text = text.replace("{{" + key + "}}", str(value))
    return text


def fmt_date(value):
    try:
        return datetime.strptime(str(value)[:10], "%Y-%m-%d").strftime("%Y.%m.%d")
    except ValueError:
        return str(value)


def news_card(row):
    news_id = row["id"]
    href = "/news/detail?id=%s" % news_id
    category = html.escape(str(row["category"]))
    title = html.escape(str(row["title"]))
    summary = html.escape(str(row["summary"]))
    cover = html.escape(str(row["cover"] or "navy"))
    index = "%02d" % (int(news_id) % 100 if str(news_id).isdigit() else 0)
    return f"""
<article class="news-card" data-reveal>
  <a class="news-cover cover-{cover}" href="{href}" tabindex="-1" aria-hidden="true">
    <span class="cover-lines"></span>
    <span class="cover-chip">{category}</span>
    <span class="cover-index">HY<span>/</span>{index}</span>
  </a>
  <div class="news-card-body">
    <div class="meta-row"><time>{fmt_date(row["published_at"])}</time><span class="meta-dot"></span><span>{category}</span></div>
    <h3><a href="{href}">{title}</a></h3>
    <p>{summary}</p>
    <a class="text-link" href="{href}">阅读全文 <span aria-hidden="true">→</span></a>
  </div>
</article>"""


def featured_news_card(row):
    href = "/news/detail?id=%s" % row["id"]
    category = html.escape(str(row["category"]))
    title = html.escape(str(row["title"]))
    summary = html.escape(str(row["summary"]))
    cover = html.escape(str(row["cover"] or "navy"))
    return f"""
<a class="news-featured" href="{href}" data-reveal>
  <span class="featured-cover cover-{cover}">
    <span class="cover-lines"></span>
    <span class="featured-badge">置顶</span>
    <span class="cover-index">HY<span>/</span>{int(row["id"]):02d}</span>
  </span>
  <span class="featured-body">
    <span class="meta-row"><time>{fmt_date(row["published_at"])}</time><span class="meta-dot"></span><span>{category}</span></span>
    <h2>{title}</h2>
    <span class="featured-summary">{summary}</span>
    <span class="text-link">阅读全文 <span aria-hidden="true">→</span></span>
  </span>
</a>"""


def search_result(row):
    return """
<a class="search-result" href="/news/detail?id=%s">
  <span class="search-result-main">
    <span class="meta-row"><time>%s</time><span class="meta-dot"></span><span>%s</span></span>
    <strong>%s</strong>
    <span class="search-result-summary">%s</span>
  </span>
  <span class="search-result-arrow" aria-hidden="true">→</span>
</a>""" % (
        row["id"],
        fmt_date(row["published_at"]),
        html.escape(str(row["category"])),
        html.escape(str(row["title"])),
        html.escape(str(row["summary"])),
    )


def solution_card(item, index):
    points = "".join("<li>%s</li>" % html.escape(point) for point in item["points"])
    return f"""
<article class="solution-card" data-reveal>
  <div class="solution-top">
    <span class="solution-icon">{ICONS[item["icon"]]}</span>
    <span class="solution-index">0{index}</span>
  </div>
  <p class="solution-en">{html.escape(item["en"])}</p>
  <h3>{html.escape(item["title"])}</h3>
  <p class="solution-desc">{html.escape(item["desc"])}</p>
  <ul class="solution-points">{points}</ul>
  <a class="text-link" href="/solutions#{item["slug"]}">了解详情 <span aria-hidden="true">→</span></a>
</article>"""


def page_error(status):
    if status == 404:
        code, heading, text = "404", "页面走丢了", "您访问的页面可能已下线，或链接地址有误。"
    elif status == 403:
        code, heading, text = "403", "没有访问权限", "当前账号无权访问该页面，如需开通请联系客户成功团队。"
    else:
        code, heading, text = "500", "页面暂时无法访问", "服务出现了一点问题，我们已经记录。请稍后重试。"
    return render_page(
        "error.html",
        title=heading,
        description=text,
        active="",
        body_class="page-error",
        error_code=code,
        error_heading=heading,
        error_text=text,
    )
