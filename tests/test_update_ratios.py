"""Separate node changes from absolute visible, old-area-based view changes."""
import pytest

from Reco.model_interface import PageSession, TOOLS


def page(child='', bounds='[0,0][100,100]', kind='ScrollView'):
    return PageSession(f'<hierarchy><node class="android.widget.{kind}" bounds="{bounds}">{child}</node></hierarchy>')


def leaf(bounds='[0,0][20,20]', text='a', kind='Button'):
    return f'<node class="android.widget.{kind}" text="{text}" bounds="{bounds}"/>'


@pytest.mark.parametrize('new_bounds,expected', [
    ('[0,0][30,20]', .5),
    ('[0,0][10,20]', .5),
    ('[10,10][30,30]', 0),
    ('[0,0][60,40]', 5),
])
def test_absolute_visible_bounds_change(new_bounds, expected):
    old = page(leaf())
    old.sync(page(leaf(new_bounds)))
    assert old.call('view_update_ratio', {'id': 2}) == min(1, expected)
    assert old.view_update_ratio(1) == pytest.approx(expected * 400 / 10000)
    assert old.node_update_ratio(2) == 1


def test_text_change_counts_old_visible_area_and_sync_resets_both():
    old = page(leaf())
    old.sync(page(leaf(text='b')))
    assert old.node_update_ratio(2) == 1
    assert old.view_update_ratio(2) == 1
    assert old.view_update_ratio(1) == .04
    old.sync(page(leaf(text='b')))
    assert old.node_update_ratio(2) == old.view_update_ratio(2) == 0


@pytest.mark.parametrize('replacement', ['', leaf(kind='ImageView')])
def test_deleted_or_replaced_counts_old_area(replacement):
    old = page(leaf())
    old.sync(page(replacement))
    assert old.view_update_ratio(1) == .04
    assert old.view_update_ratio(2) == 1
    assert old.node_update_ratio(2) == 1
    old.sync(page(replacement))
    assert old.view_update_ratio(1) == 0
    assert old.view_update_ratio(2) == 1  # historical tombstone


def test_changed_parent_stops_area_accumulation_but_children_remain_queryable():
    old = page(leaf())
    old.sync(page(leaf('[0,0][10,20]'), bounds='[0,0][200,100]'))
    assert old.view_update_ratio(1) == 0
    assert old.view_update_ratio(2) == .5
    assert old.view_update_ratio(0) == 0


def test_replaced_parent_does_not_double_count_children():
    old = page(leaf())
    old.sync(page(leaf(), kind='Button'))
    assert old.view_update_ratio(0) == 1
    assert old.view_update_ratio(1) == 1
    assert old.view_update_ratio(2) == 1
    for key in old.last_sync_stats:
        if key != 0:
            assert old.view_update_ratio(key) == 0  # new IDs have no old area


def test_insertions_have_no_old_area_and_zero_area_is_defined():
    old = page()
    old.sync(page(leaf()))
    assert old.view_update_ratio(1) == old.view_update_ratio(2) == 0
    assert old.node_update_ratio(2) == 1
    empty = page(leaf('[0,0][0,0]'))
    empty.sync(page(leaf()))
    assert empty.view_update_ratio(2) == 0
    assert empty.view_update_ratio(1) == .04


def test_interface_validation_initial_and_load(tmp_path):
    old = page(leaf())
    assert old.view_update_ratio(0) == old.node_update_ratio(0) == 0
    names = {tool['name'] for tool in TOOLS}
    assert {'node_update_ratio', 'view_update_ratio'} <= names
    assert 'update_ratio' not in names
    for name in ('node_update_ratio', 'view_update_ratio'):
        for key in (True, '1', 999):
            with pytest.raises(ValueError):
                old.call(name, {'id': key})
    with pytest.raises(ValueError):
        old.call('update_ratio', {'id': 0})
    old.sync(page(leaf('[0,0][10,20]')))
    path = tmp_path / 'page.json'
    old.save(path)
    restored = PageSession.load(path)
    assert restored.view_update_ratio(0) == restored.node_update_ratio(0) == 0


@pytest.mark.parametrize('bounds', ['', '[10,10][0,0]', '[0,0][0,5]'])
def test_unmeasurable_old_area(bounds):
    old = page(leaf(bounds))
    old.sync(page())
    assert old.view_update_ratio(2) == 0
    assert old.view_update_ratio(1) == 0


def test_sibling_absolute_changes_do_not_cancel():
    old = page(leaf() + leaf('[20,0][40,20]'))
    old.sync(page(leaf('[0,0][30,20]') + leaf('[20,0][30,20]')))
    assert old.view_update_ratio(2) == .5
    assert old.view_update_ratio(3) == .5
    assert old.view_update_ratio(1) == .04


@pytest.mark.parametrize('new_bounds', ['[0,120][20,160]', '[0,200][20,250]'])
def test_fully_offscreen_changes_are_ignored(new_bounds):
    old = page(leaf('[0,110][20,150]'))
    old.sync(page(leaf(new_bounds)))
    assert all(old.view_update_ratio(key) == 0 for key in old.last_sync_stats)


def test_partial_visibility_uses_clipped_old_and_new_areas():
    old = page(leaf('[0,90][20,130]'))
    old.sync(page(leaf('[0,80][20,140]')))
    assert old.view_update_ratio(2) == 1  # visible area 200 -> 400
    assert old.view_update_ratio(1) == .02


def test_offscreen_deletion_is_ignored_and_partial_deletion_is_clipped():
    old = page(leaf('[0,90][20,130]') + leaf('[0,110][20,150]'))
    old.sync(page())
    assert old.view_update_ratio(1) == .02
    assert old.view_update_ratio(2) == 1
    assert old.view_update_ratio(3) == 0


def test_nested_container_clips_descendants_inside_page():
    child = '<node class="android.widget.ScrollView" bounds="[0,0][50,50]">{}</node>'
    old = page(child.format(leaf('[0,60][20,80]')))
    old.sync(page(child.format(leaf('[0,60][30,90]'))))
    assert all(old.view_update_ratio(key) == 0 for key in old.last_sync_stats)


def test_overlapping_siblings_cannot_exceed_one():
    old = page(leaf('[0,0][100,100]') + leaf('[0,0][100,100]'))
    old.sync(page())
    assert old.view_update_ratio(0) == old.view_update_ratio(1) == 1


def test_visible_parent_change_excludes_child_contribution():
    old = page(leaf())
    old.sync(page(leaf('[0,0][10,20]'), bounds='[0,0][50,100]'))
    assert old.view_update_ratio(0) == old.view_update_ratio(1) == .5
    assert old.view_update_ratio(2) == .5


@pytest.mark.parametrize('bounds,expected', [('[0,90][20,130]', .02), ('[0,110][20,150]', 0)])
def test_text_change_respects_visibility(bounds, expected):
    old = page(leaf(bounds, text='a'))
    old.sync(page(leaf(bounds, text='b')))
    assert old.view_update_ratio(1) == expected


def test_parent_and_child_text_changes_are_not_double_counted():
    old = page(leaf(text='a'))
    new = page(leaf(text='b'))
    for session, text in ((old, 'old'), (new, 'new')):
        presentation = session.bundle.presentation
        source = presentation.regions[1]['sources'][0]
        presentation.nodes[source]['attributes']['text'] = text
    old.sync(new)
    assert old.view_update_ratio(1) == 1
    assert old.view_update_ratio(0) == 1


def test_text_change_takes_precedence_over_bounds_difference():
    old = page(leaf())
    old.sync(page(leaf('[0,0][10,20]', text='changed')))
    assert old.view_update_ratio(2) == 1
    assert old.view_update_ratio(1) == .04
