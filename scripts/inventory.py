"""Read-only discovery. Hash streams without displaying transcript contents."""
import argparse, hashlib, json, os, re, unicodedata
from pathlib import Path

def norm(s):
    s=unicodedata.normalize('NFKD',s.casefold())
    return ''.join(c for c in s if c.isalpha() and c!='ـ')

groups={
'main':['الدرس الرئيسي','الدرس الرئيس','Main Course','Cours principal'],
'live':['الحصة المتزامنة','الحصص المتزامنة','Live Session','Séance synchrone','Cours synchrone'],
'goals':['الأهداف الخصوصية','الأهداف الخاصة','Specific Objectives','Objectifs spécifiques'],
'activities':['الأنشطة','Activities','Activités'],
'supplement':['الموارد التكميلية','Supplementary Resources','Ressources complémentaires'],
'enrichment':['الموارد الإثرائية','Enrichment Resources','Ressources enrichissantes',"Ressources d’enrichissement"]}
outputs={norm(n) for n in ['التأليف','التلخيص','الاختبار','الاختبارات','المتابعة','الدراسة الشاملة للمادة','التفريغات','المحفوظات','المراجعة النهائية','المجاميع الأصلية']}
roles={norm(n):g for g,names in groups.items() for n in names}
def scan(root):
    rows=[];seen={};errors=[]
    for parent,dirs,names in os.walk(root,onerror=lambda e:errors.append(str(e))):
        dirs[:]=sorted(d for d in dirs if d not in {'.git','.venv','__pycache__'} and not (Path(parent)/d).is_symlink() and not getattr(Path(parent)/d,'is_junction',lambda:False)())
        for n in sorted(names):
            f=Path(parent)/n
            if f.is_symlink():continue
            rel=f.relative_to(root); ds=[norm(d) for d in rel.parts[:-1]]
            role=next((roles[d] for d in reversed(ds) if d in roles),roles.get(norm(root.name),'unknown'))
            if role=='unknown':role=roles.get(norm(f.stem),'unknown')
            if any(d in {norm('اختبارات شخصية'),norm('الذكاء الاصطناعي')} for d in ds):role='personal_review'
            if any(d in outputs for d in ds) or n=='study_manifest.json':role='output'
            elif f.suffix.lower() in {'.vtt','.srt'} or role=='live' and f.suffix.lower() in {'.md','.txt','.json','.docx'}:
                role='comparison_candidate'
            row={'path':rel.as_posix(),'role':role}
            try:
                st=f.stat(); h=hashlib.sha256()
                with f.open('rb') as stream:
                    for b in iter(lambda:stream.read(1048576),b''):h.update(b)
                digest=h.hexdigest()
                row.update(size=st.st_size,mtime_ns=st.st_mtime_ns,sha256=digest)
                if digest in seen:row['same_bytes_as']=seen[digest]
                else:seen[digest]=row['path']
            except OSError as exc:row['error']=str(exc)
            rows.append(row)
    return {'version':'1.0','root':str(root),'files':rows,'errors':errors}
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('lesson',type=Path);a.add_argument('--previous',type=Path);args=a.parse_args()
    if not args.lesson.is_dir():a.error('Missing lesson directory')
    data=scan(args.lesson.resolve())
    if args.previous:
        prev=json.loads(args.previous.read_text(encoding='utf-8-sig'))
        def index(m):return {r['path']:r.get('sha256') for r in m['files'] if r['role']!='output'}
        x,y=index(prev),index(data)
        data['changes']={'new':sorted(y.keys()-x.keys()),'missing':sorted(x.keys()-y.keys()),'changed':sorted(k for k in x.keys()&y.keys() if x[k]!=y[k])}
    print(json.dumps(data,ensure_ascii=True,indent=2))
