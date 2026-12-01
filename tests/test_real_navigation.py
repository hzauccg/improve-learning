"""A practice round carries its own catalog filters across every return path."""
import json
from html.parser import HTMLParser
from urllib.parse import parse_qs, urlencode, urlsplit

import pytest
from mathsite import real_exams
from test_site import app, register, db, csrf
from test_real_exams import submit_real


class Page(HTMLParser):
    def __init__(self, html):
        super().__init__();self.forms=[];self.links=[];self.form=None;self.link=None
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs=dict(attrs)
        if tag=='form':self.form={'action':attrs.get('action'),'fields':{}}
        elif tag=='input' and self.form is not None and attrs.get('name'):
            self.form['fields'][attrs['name']]=attrs.get('value','')
        elif tag=='a':self.link={'href':attrs.get('href'),'text':''}

    def handle_data(self, text):
        if self.link is not None:self.link['text']+=text

    def handle_endtag(self, tag):
        if tag=='form' and self.form is not None:self.forms.append(self.form);self.form=None
        elif tag=='a' and self.link is not None:self.links.append(self.link);self.link=None


def form_for(client, filters, single):
    page=Page(client.get('/real/?'+urlencode(filters)).text)
    return next(f for f in page.forms if f['action']=='/real/start' and ('question_id' in f['fields'])==single)


def returned(html, label='返回实盘'):
    return next(a['href'] for a in Page(html).links if label in a['text'])


def assert_selection(url, filters):
    assert urlsplit(url).path=='/real/' and not urlsplit(url).netloc
    assert parse_qs(urlsplit(url).query)=={k:[str(v)] for k,v in filters.items() if v and not (k=='page' and v==1)}


@pytest.mark.parametrize('single',[True,False])
def test_filters_survive_solve_feedback_result_and_header(app,single):
    client=app.test_client();register(client)
    with db(app) as con:
        q=json.loads(con.execute("SELECT source_json FROM exam_questions WHERE id='p01-q1'").fetchone()[0])
    filters=dict(paper='p01',type='选择题',chapter=q['chapterId'],knowledge=q['knowledgeIds'][0])
    form=form_for(client,filters,single)
    for key,value in filters.items():assert form['fields'][key]==value
    response=client.post(form['action'],data=form['fields']);assert response.status_code==302
    url=response.location;sid=url.rsplit('/',1)[1]
    with db(app) as con:
        row=con.execute('SELECT * FROM exam_sessions WHERE id=?',(sid,)).fetchone()
        plan=json.loads(row['plan']);saved=json.loads(row['filters'])
    assert all(saved[k]==v for k,v in filters.items())
    page=client.get(url).text
    assert_selection(returned(page),filters)
    assert_selection(returned(page,'实盘'),filters)  # header navigation
    answer=submit_real(client,url,plan[0]['id'],response='unsure')
    assert answer.status_code==302
    assert_selection(returned(client.get(answer.location).text),filters)
    assert_selection(returned(client.get(url+'/result').text,'选择下一轮真题'),filters)
    back=client.get(returned(page));assert back.status_code==200
    for key,value in filters.items():assert form_for(client,filters,True)['fields'][key]==value


def test_single_question_keeps_page_and_tabs_do_not_overwrite_each_other(app):
    client=app.test_client();register(client)
    filters=dict(type='解答题',page=2)
    first=form_for(client,filters,True)
    assert first['fields']['page']=='2'
    one=client.post(first['action'],data=first['fields']).location
    second=form_for(client,dict(paper='p01',type='选择题'),True)
    two=client.post(second['action'],data=second['fields']).location
    assert_selection(returned(client.get(one).text),filters)
    assert_selection(returned(client.get(two).text),dict(paper='p01',type='选择题'))
    assert client.get(returned(client.get(one).text)).status_code==200
    cleared=Page(client.get('/real/').text)
    assert next(f for f in cleared.forms if f['action']=='/real/start')['fields']['type']==''


def test_old_round_and_invalid_page(app):
    client=app.test_client();register(client)
    started=client.post('/real/start',data=dict(csrf=csrf(client),question_id='p01-q1')).location
    with db(app) as con:
        con.execute('UPDATE exam_sessions SET filters=? WHERE id=?',(json.dumps({'paper':'p01','type':'选择题'}),started.rsplit('/',1)[1]));con.commit()
    assert_selection(returned(client.get(started).text),dict(paper='p01',type='选择题'))
    assert client.post('/real/start',data=dict(csrf=csrf(client),question_id='p01-q1',page='bad')).status_code==400


def test_extended_school_exam_filters_are_carried_when_available(app):
    if not (real_exams.ROOT/'data/exams-shenzhen-grade8.json').exists():pytest.skip('optional school exam collection')
    client=app.test_client();register(client)
    filters=dict(collection='shenzhen-grade8-2024-2026',year='2026',semester='上',examType='期中',paper='p40',type='选择题')
    form=form_for(client,filters,True)
    response=client.post(form['action'],data=form['fields']);assert response.status_code==302
    assert_selection(returned(client.get(response.location).text),filters)
