"""同步上下文端口：由基础设施层实现（阿里云 gateway 适配器）。

上游计费项 → BillRecord 的粒度折叠（ACL 归一化）属于协议转换，
由适配器实现并自行承担契约测试；领域只声明 BillRecord 的粒度契约。
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from finops.domain.billing.model import BillRecord
from finops.domain.shared.period import Period


class BillingSourcePort(Protocol):
    """账单源端口。实现方：infrastructure/gateway/aliyun/client.py。"""

    def query_instance_bill(self, period: Period) -> Sequence[BillRecord]: ...
