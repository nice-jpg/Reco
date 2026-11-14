"""Old-tree bounds-area accounting, independent of node-count change evidence."""

from ._presentation import Regions


def area(bounds: list[int] | None) -> int:
    """Missing, inverted or empty bounds have no measurable area."""
    if bounds is None:
        return 0
    return max(0, bounds[2] - bounds[0]) * max(0, bounds[3] - bounds[1])


def clip(bounds: list[int] | None, viewport: list[int] | None) -> list[int] | None:
    """Intersect a region with its visible ancestor bounds."""
    if bounds is None or viewport is None:
        return None
    return [max(bounds[0], viewport[0]), max(bounds[1], viewport[1]),
            min(bounds[2], viewport[2]), min(bounds[3], viewport[3])]


def local_text(regions: Regions, key: int) -> tuple[str, ...]:
    """Compare owned text only; descendant summaries must not mark ancestors."""
    return tuple(regions.nodes[source]['attributes'].get('text', '')
                 for source in regions.regions[key]['sources'])


def view_update_ratios(before: Regions, after: Regions) -> dict[int, float]:
    """Absolute visible-area change relative to old visible area, capped at one.

    The old page bounds define a fixed viewport. Each side is clipped through
    its own ancestors. Children retain independent query results even when
    their parent supplies the entire contribution to its ancestors.
    """
    ratios: dict[int, float] = {}
    viewport: list[int] | None = before.regions[0]['bounds']

    def visit(old_id: int, new_id: int | None,
              old_clip: list[int] | None, new_clip: list[int] | None) -> int:
        old_bounds: list[int] | None = before.regions[old_id]['bounds']
        old_visible: list[int] | None = clip(old_bounds, old_clip)
        old_area: int = area(old_visible)
        replaced: bool = new_id is None or before.details(old_id)['type'] != after.details(new_id)['type']
        new_bounds: list[int] | None = None if replaced else after.regions[new_id]['bounds']
        new_visible: list[int] | None = clip(new_bounds, new_clip)
        new_children: list[int] = [] if replaced else after.regions[new_id]['children']
        children_change: int = 0
        for index, child in enumerate(before.regions[old_id]['children']):
            match: int | None = new_children[index] if index < len(new_children) else None
            children_change += visit(child, match, old_visible, new_visible)
        changed: int
        if replaced:
            changed = old_area
        elif local_text(before, old_id) != local_text(after, new_id):
            changed = old_area
        elif old_bounds != new_bounds:
            changed = abs(area(new_visible) - old_area)
        else:
            changed = children_change
        # Keep the actual contribution for ancestors: capping a small child's
        # ratio must not discard visible growth when measuring the whole page.
        ratios[old_id] = min(1.0, changed / old_area) if old_area else 0.0
        return changed

    visit(0, 0, viewport, viewport)
    return ratios
