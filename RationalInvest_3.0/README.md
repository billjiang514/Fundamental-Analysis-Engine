# RationalInvest - 价值投资分析终端

> 基于 Graham-Greenwald 价值投资框架的量化分析系统

## 项目状态

**当前阶段: Step 1 - 项目架构与持久化 ✅**

| 模块 | 状态 | 说明 |
|------|------|------|
| 项目架构 | ✅ 完成 | PyQt6 + Pandas + SQLite |
| 配置系统 | ✅ 完成 | 白皮书 v1.1 参数固化 |
| 存储管理 | ✅ 完成 | 原始数据与计算结果隔离 |
| API Key 加密 | ✅ 完成 | Keyring + Fernet 双方案 |
| FMP 客户端 | ✅ 完成 | QThread 异步 + Rate Limit |
| 打包脚本 | ✅ 完成 | Nuitka 配置生成 |

## 目录结构

```
rational_invest/
├── config.py              # 白皮书参数配置 (严禁随意修改)
├── main.py                # 程序入口
├── build.py               # Nuitka 打包脚本
├── requirements.txt       # 依赖清单
│
├── data/                  # 数据获取层
│   ├── __init__.py
│   └── fmp_client.py      # FMP API 客户端 + QThread Worker
│
├── logic/                 # 算法内核层 (待开发)
│   └── __init__.py
│
├── storage/               # 持久化层
│   ├── __init__.py
│   └── storage_manager.py # SQLite 存储管理
│
├── ui/                    # 界面层 (待开发)
│   └── __init__.py
│
├── utils/                 # 工具模块
│   ├── __init__.py
│   └── crypto.py          # API Key 加密存储
│
├── tests/                 # 测试模块
│   └── __init__.py
│
└── assets/                # 资源文件 (图标等)
```

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置 API Key

```bash
python main.py --setup
```

### 3. 启动程序

```bash
python main.py
```

## 数据库架构

系统使用 SQLite 实现数据持久化，严格分离原始数据与计算结果：

### raw_api_responses (原始 API 响应)
- 存储 FMP API 返回的原始 JSON
- 支持缓存和去重
- 用于审计追溯

### computed_metrics (计算结果)
- 存储算法计算的估值指标
- 关联原始数据 ID
- 包含完整计算日志

### ticker_history (查询历史)
- 记录用户查询的股票
- 支持收藏功能

### cache_metadata (缓存元数据)
- 管理数据缓存有效期
- 支持智能缓存策略

## API Key 存储

系统支持两种安全存储方案：

1. **Keyring (推荐)**: 使用操作系统原生凭证管理
   - Windows: Credential Manager
   - macOS: Keychain
   - Linux: Secret Service

2. **Fernet**: 本地加密存储
   - 使用机器唯一标识派生密钥
   - 文件权限保护

## Nuitka 打包

```bash
# 查看打包命令
python build.py --show-command

# 执行打包
python build.py --onefile
```

### cryptography 动态库问题

如果打包后运行报错找不到 `_rust` 模块，手动添加：

```bash
# 找到 cryptography 安装路径
python -c "import cryptography; print(cryptography.__file__)"

# 在 nuitka 命令中添加
--include-data-files=/path/to/_rust.so=cryptography/hazmat/bindings/
```

## 白皮书版本

**当前版本: v1.1**

### 修正内容
- [MOD-001] 内幕交易噪音过滤
- [MOD-002] CAPEX 3年滚动平均
- [MOD-003] Franchise Value 估值锚点切换
- [MOD-004] 经营租赁负债资本化

## 下一步开发计划

### Step 2: 算法内核实现
- [ ] ROE 杜邦分解算法
- [ ] FCF 质量检验算法
- [ ] NAV 重置成本计算
- [ ] EPV 盈利能力价值计算
- [ ] 综合评分系统

### Step 3: 用户界面
- [ ] PyQt6 主窗口
- [ ] 股票搜索与分析面板
- [ ] 估值报告可视化
- [ ] 期权策略建议面板

## 许可证

Private - 仅供个人投资研究使用
