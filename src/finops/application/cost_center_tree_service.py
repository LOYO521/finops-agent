"""成本中心树用例：CRUD + 层级校验（≤4 级）+ 树形返回。

领域规则在 domain/tagging/governance.py（compute_cost_center_level / ensure_deletable），
本层只做仓储编排、DomainError → AppError 翻译与输出映射。
"""

from __future__ import annotations

from dataclasses import replace

from finops.core.errors import AppError
from finops.domain.shared.errors import DomainError
from finops.domain.tagging.governance import (
    MAX_COST_CENTER_LEVEL,
    CostCenter,
    compute_cost_center_level,
    ensure_deletable,
)
from finops.domain.tagging.ports import CostCenterRepositoryPort
from finops.schemas.governance import (
    CostCenterCreateIn,
    CostCenterDeleteOut,
    CostCenterListOut,
    CostCenterOut,
    CostCenterTreeNodeOut,
    CostCenterUpdateIn,
)


def _to_out(center: CostCenter) -> CostCenterOut:
    return CostCenterOut(
        id=center.id,
        name=center.name,
        parent_id=center.parent_id,
        level=center.level,
        project=center.project,
        department=center.department,
        description=center.description,
        enabled=center.enabled,
        created_at=center.created_at,
        updated_at=center.updated_at,
    )


def _build_tree(items: list[CostCenterOut]) -> list[CostCenterTreeNodeOut]:
    nodes = {
        item.id: CostCenterTreeNodeOut(**item.model_dump(), children=[]) for item in items
    }
    roots: list[CostCenterTreeNodeOut] = []
    for item in items:
        node = nodes[item.id]
        parent = nodes.get(item.parent_id) if item.parent_id else None
        if parent is None:
            roots.append(node)
        else:
            parent.children.append(node)
    return roots


class CostCenterTreeService:
    """成本中心树应用服务。"""

    def __init__(self, repository: CostCenterRepositoryPort) -> None:
        self._repository = repository

    def list(self) -> CostCenterListOut:
        items = sorted(self._repository.list_all(), key=lambda cc: (cc.level, cc.id))
        outs = [_to_out(center) for center in items]
        return CostCenterListOut(items=outs, total=len(outs), tree=_build_tree(outs))

    def get(self, cost_center_id: str) -> CostCenterOut:
        center = self._repository.get(cost_center_id)
        if center is None:
            raise AppError("NOT_FOUND", f"成本中心不存在: {cost_center_id}", 404)
        return _to_out(center)

    def create(self, payload: CostCenterCreateIn) -> CostCenterOut:
        existing = list(self._repository.list_all())
        if any(item.id == payload.id for item in existing):
            raise AppError("INVALID_TAG_VALUE", f"成本中心已存在: {payload.id}", 422)
        parent_id = payload.parent_id.strip() if payload.parent_id else None
        try:
            level = compute_cost_center_level(
                existing, item_id=payload.id, parent_id=parent_id
            )
            center = CostCenter(
                id=payload.id.strip(),
                name=payload.name.strip(),
                parent_id=parent_id,
                level=level,
                project=payload.project.strip(),
                department=payload.department.strip(),
                description=payload.description.strip(),
                enabled=payload.enabled,
            )
            center.validate()
        except DomainError as exc:
            raise AppError(exc.code, exc.message, 422) from exc
        return _to_out(self._repository.save(center))

    def update(self, cost_center_id: str, payload: CostCenterUpdateIn) -> CostCenterOut:
        existing = list(self._repository.list_all())
        current = next((item for item in existing if item.id == cost_center_id), None)
        if current is None:
            raise AppError("NOT_FOUND", f"成本中心不存在: {cost_center_id}", 404)
        parent_id = payload.parent_id.strip() if payload.parent_id else None
        try:
            level = compute_cost_center_level(
                existing, item_id=cost_center_id, parent_id=parent_id
            )
            center = CostCenter(
                id=current.id,
                name=payload.name.strip(),
                parent_id=parent_id,
                level=level,
                project=payload.project.strip(),
                department=payload.department.strip(),
                description=payload.description.strip(),
                enabled=payload.enabled,
                created_at=current.created_at,
            )
            center.validate()
            # 变更父节点时同步下推子树层级，超过 4 级拒绝
            new_levels: dict[str, int] = {cost_center_id: level}
            children_map: dict[str | None, list[CostCenter]] = {}
            for item in existing:
                children_map.setdefault(item.parent_id, []).append(item)
            stack = [cost_center_id]
            while stack:
                parent = stack.pop()
                for child in children_map.get(parent, []):
                    child_level = new_levels[parent] + 1
                    if child_level > MAX_COST_CENTER_LEVEL:
                        raise DomainError(
                            "INVALID_RANGE",
                            f"成本中心最多支持 {MAX_COST_CENTER_LEVEL} 级，"
                            f"节点 {child.id} 将超过限制",
                        )
                    new_levels[child.id] = child_level
                    stack.append(child.id)
        except DomainError as exc:
            raise AppError(exc.code, exc.message, 422) from exc
        saved = self._repository.save(center)
        for item in existing:
            if item.id == cost_center_id:
                continue
            target_level = new_levels.get(item.id)
            if target_level is not None and target_level != item.level:
                self._repository.save(replace(item, level=target_level))
        return _to_out(saved)

    def delete(self, cost_center_id: str) -> CostCenterDeleteOut:
        existing = list(self._repository.list_all())
        if not any(item.id == cost_center_id for item in existing):
            raise AppError("NOT_FOUND", f"成本中心不存在: {cost_center_id}", 404)
        try:
            ensure_deletable(existing, cost_center_id)
        except DomainError as exc:
            raise AppError(exc.code, exc.message, 422) from exc
        self._repository.delete(cost_center_id)
        return CostCenterDeleteOut(id=cost_center_id, deleted=True)


__all__ = ["CostCenterTreeService"]
