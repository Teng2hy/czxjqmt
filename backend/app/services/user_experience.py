"""新手引导与用户体验服务."""
from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)

# 新手引导步骤
GUIDE_STEPS: list[dict[str, Any]] = [
    {
        "id": "welcome",
        "title": "欢迎使用玄鲸量化交易系统",
        "description": "让我们快速了解系统的核心功能",
        "target": "",
        "placement": "center",
        "order": 1,
    },
    {
        "id": "sidebar",
        "title": "导航菜单",
        "description": "通过左侧菜单访问各个功能模块，包括控制台、行情、策略、交易等",
        "target": "[data-guide='sidebar']",
        "placement": "right",
        "order": 2,
    },
    {
        "id": "settings",
        "title": "添加交易所账户",
        "description": "首先需要在设置页面添加交易所API Key，建议先使用TestNet模式体验",
        "target": "[data-guide='settings']",
        "placement": "right",
        "order": 3,
    },
    {
        "id": "market",
        "title": "查看行情",
        "description": "在行情页面查看实时K线和价格数据",
        "target": "[data-guide='market']",
        "placement": "right",
        "order": 4,
    },
    {
        "id": "strategy-market",
        "title": "策略市场",
        "description": "浏览和订阅内置策略模板，快速开始量化交易",
        "target": "[data-guide='strategy-market']",
        "placement": "right",
        "order": 5,
    },
    {
        "id": "editor",
        "title": "策略编辑器",
        "description": "使用代码编辑器编写自定义策略，支持AI助手生成策略代码",
        "target": "[data-guide='editor']",
        "placement": "right",
        "order": 6,
    },
    {
        "id": "trading",
        "title": "实盘交易",
        "description": "在交易页面快速下单、管理持仓和委托，实盘需谨慎操作",
        "target": "[data-guide='trading']",
        "placement": "right",
        "order": 7,
    },
    {
        "id": "risk",
        "title": "风控与熔断",
        "description": "5层风控自动保护，4级熔断机制确保资金安全",
        "target": "[data-guide='risk']",
        "placement": "right",
        "order": 8,
    },
    {
        "id": "ai",
        "title": "AI智能助手",
        "description": "用自然语言生成策略、优化策略、分析行情",
        "target": "[data-guide='ai']",
        "placement": "right",
        "order": 9,
    },
    {
        "id": "complete",
        "title": "准备就绪！",
        "description": "你已了解系统的核心功能，建议先在模拟盘体验，再考虑实盘交易。如有问题，可随时询问AI助手或查看文档中心。",
        "target": "",
        "placement": "center",
        "order": 10,
    },
]

# 快捷键列表
SHORTCUTS: list[dict[str, str]] = [
    {"key": "Ctrl + K", "description": "打开搜索/命令面板"},
    {"key": "Ctrl + /", "description": "显示快捷键列表"},
    {"key": "Ctrl + 1-9", "description": "切换侧边栏菜单项"},
    {"key": "Esc", "description": "关闭弹窗/抽屉"},
    {"key": "Ctrl + S", "description": "保存（策略编辑器）"},
    {"key": "Ctrl + Enter", "description": "执行/提交"},
]


def get_guide_steps() -> list[dict[str, Any]]:
    """获取引导步骤."""
    return sorted(GUIDE_STEPS, key=lambda x: x["order"])


def get_shortcuts() -> list[dict[str, str]]:
    """获取快捷键列表."""
    return SHORTCUTS
