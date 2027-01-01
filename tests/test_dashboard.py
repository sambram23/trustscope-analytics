from streamlit.testing.v1 import AppTest
from generate import generate, ROOT
from etl import load

def test_dashboard_filter(tmp_path,monkeypatch):
    raw=tmp_path/'raw.csv'; generate(raw,500,42)
    url='sqlite:///'+str(tmp_path/'demo.db')
    load(raw,url,None)
    monkeypatch.setenv('DATABASE_URL',url)
    at=AppTest.from_file(str(ROOT/'app.py'),default_timeout=30).run()
    assert not at.exception
    assert at.metric[0].value=='500'
    at.multiselect[0].set_value(['Privacy']).run()
    assert not at.exception
    assert 0<int(at.metric[0].value)<500
