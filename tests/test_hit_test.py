"""Coordinate lookup follows public ancestry while using source geometry."""
import pytest

from Reco.model_interface import PageSession


XML = '''<hierarchy><node class="android.widget.ScrollView" bounds="[0,0][100,100]">
<node clickable="true" bounds="[10,10][90,90]">
<node class="android.widget.TextView" text="label" bounds="[20,20][40,40]"/>
</node></node></hierarchy>'''


def test_leaf_to_root_limit_and_node_contract():
    page = PageSession(XML)
    result = page.call('page_nodes_at', {'x': 20, 'y': 20})
    assert [n['type'] for n in result] == ['text', 'clickable', 'scrollable']
    assert result == [page.call('page_node', {'key': n['id']}) for n in result]
    assert [n['type'] for n in page.page_nodes_at(40, 40)] == ['clickable', 'scrollable', 'page']
    assert [n['type'] for n in page.page_nodes_at(0, 0)] == ['scrollable', 'page']
    assert page.page_nodes_at(100, 50) == []
    assert page.page_nodes_at(-1, 0) == []


def test_overlap_depth_then_later_source_and_visibility():
    xml = '''<hierarchy><node bounds="[0,0][100,100]">
    <node clickable="true" text="first" bounds="[0,0][100,100]"/>
    <node clickable="true" text="last" bounds="[0,0][100,100]"/>
    <node visible-to-user="false"><node clickable="true" text="hidden" bounds="[0,0][100,100]"/></node>
    </node></hierarchy>'''
    assert PageSession(xml).page_nodes_at(50, 50)[0]['summary'] == 'last'
    deeper = xml.replace('text="first" bounds="[0,0][100,100]"/>',
                         'text="first" bounds="[0,0][100,100]"><node class="android.widget.TextView" text="deep" bounds="[0,0][100,100]"/></node>')
    assert PageSession(deeper).page_nodes_at(50, 50)[0]['summary'] == 'deep'


def test_merged_geometry_gap_and_ancestor_clipping():
    xml = '''<hierarchy><node bounds="[0,0][100,100]">
    <node class="android.widget.TextView" text="left" bounds="[0,0][20,20]"/>
    <node class="android.widget.TextView" text="right" bounds="[80,0][120,20]"/>
    </node></hierarchy>'''
    page = PageSession(xml)
    assert page.page_nodes_at(10, 10)[0]['type'] == 'text'
    assert [n['type'] for n in page.page_nodes_at(50, 10)] == ['page']
    assert page.page_nodes_at(110, 10) == []
    assert PageSession('<hierarchy><node text="no bounds"/></hierarchy>').page_nodes_at(0, 0) == []


def test_aliases_sync_and_save_load(tmp_path):
    page = PageSession(XML)
    key = page.page_nodes_at(20, 20)[0]['id']
    page.update_aaid(key, '12')
    page.sync(PageSession(XML.replace('label', 'changed')))
    assert page.page_nodes_at(20, 20)[0]['aaid'] == '12'
    assert page.page_nodes_at(20, 20)[0]['summary'] == 'changed'
    page.sync(PageSession(XML.replace('android.widget.TextView', 'android.widget.Button')))
    assert page.page_nodes_at(20, 20)[0]['id'] != key
    page.save(tmp_path)
    assert PageSession.load(tmp_path).page_nodes_at(20, 20)[0]['type'] == 'button'


@pytest.mark.parametrize('value', [True, 1.5, '20', None])
def test_reject_noninteger_coordinates(value):
    page = PageSession(XML)
    with pytest.raises(ValueError):
        page.page_nodes_at(value, 20)
    with pytest.raises(ValueError):
        page.call('page_nodes_at', {'x': 20, 'y': value})
