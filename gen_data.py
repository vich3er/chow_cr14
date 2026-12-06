"""Генерує демо-сховище знань (фідбеки пацієнтів + семантична мережа) у двох замірах:
T1 = 2026-11-01 (до очищення), T2 = 2026-12-01 (після очищення + нові дані). Детерміновано (seed)."""
import sqlite3, random, shutil, os, datetime as dt, hashlib
random.seed(14)
D=dt.datetime
CONCEPTS=[ # name, type, parent, stem
('Комунікація','Аспект',None,'комунік'),('Лікування','Аспект',None,'лікуванн'),('Організація','Аспект',None,'організ'),
('Інфраструктура','Аспект',None,'інфраструкт'),('Безпека','Аспект',None,'безпек'),('Фінанси','Аспект',None,'оплат'),
('Пояснення діагнозу','Фактор','Комунікація','діагноз'),('Ввічливість персоналу','Фактор','Комунікація','ввічлив'),
('Полегшення симптомів','Фактор','Лікування','полегш'),('Побічні ефекти','Фактор','Лікування','побічн'),('Біль під час процедур','Фактор','Лікування','біль'),
('Час очікування','Фактор','Організація','черг'),('Запис на прийом','Фактор','Організація','запис'),('Передача між відділеннями','Фактор','Організація','передач'),
('Чистота палат','Фактор','Інфраструктура','чистот'),('Харчування','Фактор','Інфраструктура','харчув'),('Навігація в корпусі','Фактор','Інфраструктура','навігац'),
('Дотримання гігієни','Фактор','Безпека','гігієн'),('Помилки в призначеннях','Фактор','Безпека','помилк'),('Прозорість цін','Фактор','Фінанси','ціни')]
PHR={'діагноз':'Лікар не пояснив діагноз','ввічлив':'Персонал був ввічливий','полегш':'Відчув полегшення після курсу','побічн':'Були сильні побічні реакції',
'біль':'Процедура була болісна, біль не минав','черг':'Дуже довга черга до кабінету','запис':'Запис на прийом працює погано','передач':'Передача даних між відділеннями затрималась',
'чистот':'У палаті чистота на висоті','харчув':'Харчування одноманітне','навігац':'Важко знайти кабінет, немає навігації','гігієн':'Гігієна дотримується',
'помилк':'У призначеннях знайшли помилку','ціни':'Ціни непрозорі, оплата неясна','комунік':'Комунікація з лікарем добра','лікуванн':'Лікування допомогло',
'організ':'Організація прийому хаотична','інфраструкт':'Інфраструктура застаріла','безпек':'Безпека пацієнта викликає питання','оплат':'Оплата складна'}
POS={'ввічлив','полегш','чистот','гігієн','комунік','лікуванн'}
DEPS=['CARD','NEUR','SURG','THER','PEDI','LAB','REHB','RECP']
SCHEMA="""
CREATE TABLE concept(concept_id INTEGER PRIMARY KEY, name TEXT, type TEXT, stem TEXT);
CREATE TABLE relation(subject_id INT, predicate TEXT, object_id INT);
CREATE TABLE feedback(feedback_id INTEGER PRIMARY KEY, patient_pseudo TEXT, dept_code TEXT, channel TEXT,
  created_at TEXT, ingested_at TEXT, text TEXT, rating INT, sentiment_pred TEXT, sentiment_gold TEXT);
CREATE TABLE feedback_concept(feedback_id INT, concept_id INT);
CREATE TABLE query_log(concept_id INT, queried_at TEXT);
CREATE TABLE meta(key TEXT, value TEXT);
"""
def label(stem,r): 
    return 'pos' if stem in POS else 'neg'
def make_feedbacks(con,start_id,n,d0,d1,miss,lag_rate,invalid,dup,unlinked):
    cur=con.cursor(); ids=[]; truth={}
    span=(d1-d0).days
    for i in range(n):
        fid=start_id+i; stem=random.choice(list(PHR)); cid=[c for c,x in enumerate(CONCEPTS,1) if x[3]==stem][0]
        created=d0+dt.timedelta(days=random.randint(0,span),hours=random.randint(7,20))
        lag=random.uniform(30,200) if random.random()<lag_rate else random.uniform(0.2,20)
        ing=created+dt.timedelta(hours=lag)
        true=label(stem,0); 
        if random.random()<.15: true='neu'
        rating={'pos':random.choice([4,5]),'neg':random.choice([1,2]),'neu':3}[true]
        dept=random.choice(DEPS); ch=random.choice(['Анкета','Застосунок','Кол-центр','Кіоск','E-mail'])
        text=PHR[stem]+'.'
        if random.random()<miss: dept=None
        if random.random()<miss: ch=None
        pred=true if random.random()<ACC else random.choice([x for x in ('pos','neg','neu') if x!=true])
        if random.random()<miss*.7: pred=None
        if random.random()<invalid: rating=random.choice([0,7,9])
        pat=hashlib.sha1(str(random.randint(1,400)).encode()).hexdigest()[:10]
        cur.execute("insert into feedback values(?,?,?,?,?,?,?,?,?,NULL)",(fid,pat,dept,ch,created.isoformat(' ',timespec='minutes'),ing.isoformat(' ',timespec='minutes'),text,rating,pred))
        truth[fid]=true
        if random.random()>unlinked: cur.execute("insert into feedback_concept values(?,?)",(fid,cid))
        ids.append(fid)
    # дублікати: точна копія (той самий пацієнт, текст, дата)
    for fid in random.sample(ids,int(n*dup)):
        row=cur.execute("select * from feedback where feedback_id=?",(fid,)).fetchone()
        nid=start_id+n+fid; cur.execute("insert into feedback values(?,?,?,?,?,?,?,?,?,NULL)",(nid,)+row[1:9]); truth[nid]=truth[fid]
        cur.execute("insert into feedback_concept select ?,concept_id from feedback_concept where feedback_id=?",(nid,fid))
    return truth
def build_t1(path):
    global ACC
    if os.path.exists(path): os.remove(path)
    con=sqlite3.connect(path); con.executescript(SCHEMA)
    con.executemany("insert into concept values(?,?,?,?)",[(i,n,t,s) for i,(n,t,p,s) in enumerate(CONCEPTS,1)])
    name2id={c[0]:i for i,c in enumerate(CONCEPTS,1)}
    rel=[(i,'is_a',name2id[p]) for i,(n,t,p,s) in enumerate(CONCEPTS,1) if p]
    rel+=[(name2id['Час очікування'],'causes',name2id['Запис на прийом']),(name2id['Помилки в призначеннях'],'causes',name2id['Передача між відділеннями']),(name2id['Побічні ефекти'],'related_to',name2id['Біль під час процедур'])]
    rel+=[(name2id['Комунікація'],'is_a',name2id['Пояснення діагнозу']),(name2id['Лікування'],'causes',name2id['Побічні ефекти']),(5,'is_a',5)]  # 3 порушення типів
    con.executemany("insert into relation values(?,?,?)",rel)
    ACC=.80
    truth=make_feedbacks(con,1,1500,D(2026,1,1),D(2026,10,31),miss=.05,lag_rate=.40,invalid=.04,dup=.05,unlinked=.15)
    gold=random.sample(sorted(truth),150)
    for f in gold: con.execute("update feedback set sentiment_gold=? where feedback_id=?",(truth[f],f))
    # журнал запитів до мережі: у жовтні використовується лише частина концептів
    for _ in range(30):
        c=random.choice(range(1,9)) if random.random()<.90 else random.randint(1,20)
        con.execute("insert into query_log values(?,?)",(c,(D(2026,10,1)+dt.timedelta(days=random.randint(0,30))).isoformat(' ')))
    con.commit(); return con,truth,gold
def build_t2(src,dst,truth,gold):
    global ACC
    shutil.copy(src,dst); con=sqlite3.connect(dst); c=con.cursor()
    # 1) дедуплікація
    c.execute("""delete from feedback where feedback_id in (select f.feedback_id from feedback f join feedback g
      on f.patient_pseudo=g.patient_pseudo and f.text=g.text and f.created_at=g.created_at and f.feedback_id>g.feedback_id)""")
    c.execute("delete from feedback_concept where feedback_id not in (select feedback_id from feedback)")
    # 2) імпутація відділення за іншими відгуками пацієнта; канал -> 'Невідомо' виключено (залишаємо NULL, лише відділення)
    for fid,pat in c.execute("select feedback_id,patient_pseudo from feedback where dept_code is null").fetchall():
        r=con.execute("select dept_code from feedback where patient_pseudo=? and dept_code is not null group by dept_code order by count(*) desc limit 1",(pat,)).fetchone()
        if r: con.execute("update feedback set dept_code=? where feedback_id=?",(r[0],fid))
    # 3) виправлення некоректних оцінок: за тональністю (правило: neg->1..2, neu->3, pos->4..5)
    c.execute("update feedback set rating=NULL where rating not between 1 and 5")
    # 4) зв'язування за ключовими основами концептів
    concepts=c.execute("select concept_id,stem from concept").fetchall()
    for fid,text in c.execute("select feedback_id,text from feedback where feedback_id not in (select feedback_id from feedback_concept)").fetchall():
        for cid,stem in concepts:
            if stem in text.lower(): con.execute("insert into feedback_concept values(?,?)",(fid,cid)); break
    # 5) видалення ребер, що порушують типові обмеження
    c.execute("delete from relation where subject_id=object_id")
    c.execute("""delete from relation where predicate='is_a' and subject_id in (select concept_id from concept where type='Аспект')""")
    c.execute("""delete from relation where predicate='causes' and subject_id in (select concept_id from concept where type='Аспект')""")
    # 6) покращений класифікатор: виправляє ~60% помилок (емуляція перенавчання)
    for fid,pred in c.execute("select feedback_id,sentiment_pred from feedback where sentiment_pred is not null").fetchall():
        if fid in truth and pred!=truth[fid] and random.random()<.60: con.execute("update feedback set sentiment_pred=? where feedback_id=?",(truth[fid],fid))
    # нові дані листопада: автоматизований конвеєр (менше дефектів, менший лаг)
    ACC=.90
    con2=con; nt=make_feedbacks(con2,10000,320,D(2026,11,1),D(2026,11,30),miss=.015,lag_rate=.10,invalid=.01,dup=.01,unlinked=.04)
    for f in c.execute("select feedback_id from feedback where feedback_id>=10000 and text like '%.'").fetchall(): pass
    # нові відгуки теж проходять дедуплікацію
    c.execute("""delete from feedback where feedback_id in (select f.feedback_id from feedback f join feedback g
      on f.patient_pseudo=g.patient_pseudo and f.text=g.text and f.created_at=g.created_at and f.feedback_id>g.feedback_id)""")
    c.execute("delete from feedback_concept where feedback_id not in (select feedback_id from feedback)")
    # золота вибірка поповнюється (повторний аудит): 150 -> 200 розмічених
    extra=random.sample([f for f in nt if f in nt],50)
    for f in extra:
        con.execute("update feedback set sentiment_gold=? where feedback_id=?",(nt[f],f))
    # журнал запитів у листопаді: чат-бот підключено, покриття концептів ширше
    for _ in range(110):
        cc=random.randint(1,20) if random.random()<.7 else random.randint(1,8)
        con.execute("insert into query_log values(?,?)",(cc,(D(2026,11,1)+dt.timedelta(days=random.randint(0,29))).isoformat(' ')))
    con.commit()
if __name__=='__main__':
    con,truth,gold=build_t1('kms_t1.db'); con.close()
    build_t2('kms_t1.db','kms_t2.db',truth,gold)
    for p in ('kms_t1.db','kms_t2.db'):
        c=sqlite3.connect(p); print(p,c.execute('select count(*) from feedback').fetchone(),c.execute('select count(*) from relation').fetchone())
