"""Coordinate lookup over source geometry, returning public region details."""

from ._presentation import box


def nodes_at(presentation, x: int, y: int) -> list[dict]:
    """Return at most three public regions from the deepest hit toward root."""
    if type(x) is not int or type(y) is not int:
        raise ValueError("Expected x: int and y: int")

    # Source order is XML preorder. Bounds clip descendants; absent bounds do
    # not establish a hit but allow children with their own geometry to match.
    eligibility = {}
    depths = {}
    selected = None
    selected_depth = -1
    for source, node in presentation.nodes.items():
        parent = node["parent"]
        attributes = node["attributes"]
        bounds = box(attributes)
        inside = bounds is not None and bounds[0] <= x < bounds[2] and bounds[1] <= y < bounds[3]
        eligible = (
            eligibility.get(parent, True)
            and attributes.get("visible-to-user") != "false"
            and attributes.get("displayed") != "false"
            and (bounds is None or inside)
        )
        eligibility[source] = eligible
        depth = depths[source] = depths.get(parent, -1) + 1
        if eligible and inside and depth >= selected_depth:
            selected, selected_depth = source, depth

    if selected is None:
        return []
    parents = {child: key for key, region in presentation.regions.items()
               for child in region["children"]}
    key = presentation.owner[selected]
    result = []
    while key is not None and len(result) < 3:
        result.append(presentation.details(key))
        key = parents.get(key)
    return result
