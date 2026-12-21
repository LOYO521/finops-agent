"""产品中文名称目录：优先使用云上 ProductName，缺失时按产品 code 兜底映射。

映射来源：
- 真实账单（BSS DescribeInstanceBill 返回的 ProductName）；
- 演示 seed 使用的历史产品 code（bailian / rds / eip / slb 等）。
未收录的 code 原样返回，避免伪造名称。
"""

from __future__ import annotations

PRODUCT_NAME_BY_CODE: dict[str, str] = {
    # 真实阿里云账单产品（与云上 ProductName 对齐）
    "agentteams": "智能体构建和治理平台 AgentCore",
    "sfm": "大模型服务平台百炼",
    "sls": "日志服务",
    "xtrace": "应用实时监控服务",
    "oss": "对象存储",
    "ecs": "云服务器 ECS",
    "lingma": "Qoder CN",
    "cms": "云监控",
    "prometheus": "云监控",
    "fc": "函数计算",
    "mns": "云消息队列 MQ",
    "domain": "域名与网站",
    "cdt": "云数据传输",
    # 演示 seed 历史产品 code
    "bailian": "大模型服务平台百炼",
    "rds": "云数据库 RDS",
    "eip": "弹性公网 IP",
    "slb": "负载均衡 SLB",
}


def product_display_name(product_code: str, product_name: str | None = None) -> str:
    """解析产品展示名：云上中文名优先，其次兜底映射，未知 code 原样返回。"""
    name = (product_name or "").strip()
    if name:
        return name
    code = (product_code or "").strip()
    if not code:
        return "未知产品"
    return PRODUCT_NAME_BY_CODE.get(code, code)


__all__ = ["PRODUCT_NAME_BY_CODE", "product_display_name"]
