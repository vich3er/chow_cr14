"""Метрики якості знань для KMS (фідбеки пацієнтів + семантична мережа).
Запуск: python metrics.py kms_t1.db:2026-11-01 kms_t2.db:2026-12-01"""
import sqlite3, sys, json, math, datetime as dt, csv
VALID_DEPT=('CARD','NEUR','SURG','THER','PEDI','LAB','REHB','RECP')
# Пороги: (мінімально прийнятне значення) для двох сценаріїв
THR={'chat': {'M1':.95,'M2':.85,'M3':.90,'M4':.90,'M5':.95,'M6':.97,'M7':.90,'M8':.50},
     'audit':{'M1':.99,'M2':.95,'M3':.98,'M4':.70,'M5':.99,'M6':.99,'M7':.80,'M8':.20}}
META=[('M1','Повнота (Completeness)','Відгуки з усіма обов’язковими полями / усі відгуки'),
('M2','Точність (Accuracy)','Збіг тональності з золотою вибіркою / розмір вибірки'),
('M3','Несуперечність (Consistency)','Ребра мережі, що відповідають типовим обмеженням / усі ребра'),
('M4','Актуальність (Timeliness)','Відгуки за 30 днів, внесені ≤24 год після події / відгуки за 30 днів'),
('M5','Унікальність (Uniqueness)','1 − дублікати / усі відгуки'),
('M6','Валідність (Validity)','Записи, що проходять доменні правила / усі записи'),
('M7','Покриття мережею (Coverage)','Відгуки, прив’язані ≥1 концепту / усі відгуки'),
('M8','Використання (Usage)','Концепти із запитами за 30 днів / усі концепти')]
def wilson(k,n,z=1.96):
    if n==0: return (0,0)
    p=k/n; d=1+z*z/n; c=p+z*z/(2*n); m=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n)); return ((c-m)/d,(c+m)/d)
def compute(path,as_of):
    con=sqlite3.connect(path); q=lambda s,*a: con.execute(s,a).fetchone()[0]
    asof=dt.datetime.fromisoformat(as_of); w0=(asof-dt.timedelta(days=30)).isoformat(' '); a=asof.isoformat(' ')
    n=q("select count(*) from feedback"); r={}
    r['M1']=q("select count(*) from feedback where dept_code is not null and channel is not null and created_at is not null and text is not null and sentiment_pred is not null")/n
    gn=q("select count(*) from feedback where sentiment_gold is not null")
    gk=q("select count(*) from feedback where sentiment_gold is not null and sentiment_pred=sentiment_gold")
    r['M2']=gk/gn; ci=wilson(gk,gn)
    cons={c:t for c,t in con.execute("select concept_id,type from concept")}
    rels=con.execute("select subject_id,predicate,object_id from relation").fetchall()
    def ok(s,p,o):
        if s==o: return False
        ts,to=cons[s],cons[o]
        return {'is_a':(ts,to)==('Фактор','Аспект'),'part_of':(ts,to)==('Фактор','Аспект'),
                'causes':(ts,to)==('Фактор','Фактор'),'related_to':(ts,to)==('Фактор','Фактор')}.get(p,False)
    r['M3']=sum(ok(*x) for x in rels)/len(rels)
    wn=q("select count(*) from feedback where created_at>? and created_at<=?",w0,a)
    wk=q("select count(*) from feedback where created_at>? and created_at<=? and (julianday(ingested_at)-julianday(created_at))*24<=24",w0,a)
    r['M4']=wk/wn
    r['M5']=1-(n-q("select count(*) from (select distinct patient_pseudo,text,created_at from feedback)"))/n
    bad=q("""select count(*) from feedback where (rating is not null and rating not between 1 and 5) or created_at>? or ingested_at<created_at
             or (dept_code is not null and dept_code not in (%s)) or (sentiment_pred is not null and sentiment_pred not in ('pos','neg','neu'))"""%','.join("'%s'"%d for d in VALID_DEPT),a)
    r['M6']=1-bad/n
    r['M7']=q("select count(distinct feedback_id) from feedback_concept where feedback_id in (select feedback_id from feedback)")/n
    r['M8']=q("select count(distinct concept_id) from query_log where queried_at>? and queried_at<=?",w0,a)/q("select count(*) from concept")
    extra={'n_feedback':n,'n_gold':gn,'acc_ci95':[round(ci[0],3),round(ci[1],3)],'n_window':wn,'n_relations':len(rels)}
    return r,extra
def main(args):
    snaps=[x.split(':') for x in args]; out={}
    for p,d in snaps: out[d]=compute(p,d)
    json.dump({d:{'metrics':v[0],'extra':v[1]} for d,v in out.items()},open('metrics_results.json','w'),ensure_ascii=False,indent=1)
    with open('metrics_results.csv','w',newline='',encoding='utf-8') as f:
        w=csv.writer(f); w.writerow(['metric','name','snapshot','value','thr_chat','pass_chat','thr_audit','pass_audit'])
        for d,(r,_) in out.items():
            for m,nm,_f in META:
                w.writerow([m,nm,d,round(r[m],4),THR['chat'][m],r[m]>=THR['chat'][m],THR['audit'][m],r[m]>=THR['audit'][m]])
    for d,(r,e) in out.items():
        print(d,{k:round(v,3) for k,v in r.items()},e)
    return out
if __name__=='__main__': main(sys.argv[1:] or ['kms_t1.db:2026-11-01','kms_t2.db:2026-12-01'])
