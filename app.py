"""Butler Community College WBB 2025-26 alumni monitor.
Launch: pip install -r requirements.txt && streamlit run app.py
Public source website structures change; unverified values are never fabricated.
"""
import io
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
import pandas as pd
import requests
import streamlit as st
from bs4 import BeautifulSoup

st.set_page_config(page_title="Butler WBB Alumni Tracker",page_icon="🏀",layout="wide")
HERE=Path(__file__).resolve().parent
SEED=json.loads((HERE/'butler_roster_seed.json').read_text(encoding='utf-8'))
ROSTER_URL='https://www.butlergrizzlies.com/sports/wbkb/2025-26/roster'
RETURNERS_URL='https://butlergrizzlies.com/sports/wbkb/2026-27/roster'
# URLs of first-party statistical summaries and publicly accessible college gamelogs.
TEAMSTAT={
 'Georgia Southwestern State':'https://www.gswcanes.com/sports/womens-basketball/stats',
 'Midwestern State':'https://msumustangs.com/sports/womens-basketball/stats/2026-27',
 'Missouri Western State':'https://gogriffons.com/sports/womens-basketball/stats/2026-27',
 'University of Tampa':'https://www.tampaspartans.com/sports/wbkb/2026-27/teams/tampa',
 'Butler Community College':'https://www.butlergrizzlies.com/sports/wbkb/2026-27/teams/butlercommunitycollegeks',
}
ESPN={
 'Ashley Singhateh':'5459402',
 'Mya Mayberry':'5462283',
}
ESPN_URL='https://site.web.api.espn.com/apis/common/v3/sports/basketball/womens-college-basketball/athletes/{id}/{kind}'
HEAD={'User-Agent':'Mozilla/5.0 (compatible; ButlerWBBAlumniMonitor/1.0; public stats dashboard)'}

@st.cache_data(ttl=1800,show_spinner=False)
def download(url):
    if not url.startswith('https://'): raise ValueError('HTTPS sources only')
    res=requests.get(url,headers=HEAD,timeout=14)
    res.raise_for_status()
    return res.text

@st.cache_data(ttl=1800,show_spinner=False)
def json_get(url):
    if not url.startswith('https://'): raise ValueError('HTTPS sources only')
    res=requests.get(url,headers=HEAD,timeout=14)
    res.raise_for_status()
    return res.json()

def norm(s):
    return re.sub('[^a-z]','',str(s).casefold())

def flatten_header(dataframe):
    frame=dataframe.copy()
    frame.columns=[' '.join(str(x) for x in c if str(x)!='nan') if isinstance(c,tuple) else str(c) for c in frame.columns]
    return frame

def find_row(table,name):
    frame=flatten_header(table)
    n=norm(name)
    for _,row in frame.iterrows():
        first=' '.join(str(x) for x in row.iloc[:3] if pd.notna(x))
        if n in norm(first): return frame,row
    return None,None

def nfloat(val):
    if val is None: return None
    s=str(val).replace(',','').strip()
    if s in ('-','—','nan','None',''): return None
    try: return float(s.replace('%',''))
    except ValueError: return None

def get_col(frame,row,patterns):
    for word in patterns:
        matches=[col for col in frame.columns if re.search(word,str(col),re.I)]
        for col in matches:
            v=nfloat(row[col]);
            if v is not None: return v
    return None

def sidearm_season(url,name):
    """Extract averages from official Sidearm HTML tables if present."""
    tables=pd.read_html(io.StringIO(download(url)))
    for table in tables:
        frame,row=find_row(table,name)
        if row is None:continue
        # Sidearm flattened headers: scoring PTS AVG, rebounds TOT AVG, AST.
        score=get_col(frame,row,[r'PTS.*AVG',r'PPG',r'POINTS.*PER GAME'])
        reb=get_col(frame,row,[r'REB.*AVG',r'RPG',r'REBOUNDS.*PER GAME'])
        ast=get_col(frame,row,[r'AST.*AVG',r'APG',r'ASSISTS.*PER GAME'])
        # A table with totals is not silently treated as per-game averages.
        if score is not None or reb is not None or ast is not None:
            return {'ppg':score,'rpg':reb,'apg':ast}
    return {}

def presto_season(url):
    txt=BeautifulSoup(download(url),'html.parser').get_text(' ',strip=True)
    # Prestosports bio lists "gp 5 pts/g 1.8 ... reb/g 1.4 a/g 0.0".
    out={}
    for key,rx in [('ppg',r'\bpts/g\s+([\d.]+)'),('rpg',r'\breb/g\s+([\d.]+)'),('apg',r'\ba/g\s+([\d.]+)')]:
        m=re.search(rx,txt,re.I)
        if m:out[key]=float(m.group(1))
    return out

def espn_stats(id):
    """Unofficial ESPN public endpoint; fail closed if schema changes."""
    data=json_get(ESPN_URL.format(id=id,kind='stats')+'?region=us&lang=en')
    # ESPN has several versions of the athletes stats response.
    categories=[]
    for block in data.get('categories',[]): categories.append(block)
    for block in data.get('splits',{}).get('categories',[]):categories.append(block)
    for season in data.get('seasons',[]):
        if str(season.get('year'))=='2027':categories+=season.get('categories',[])
    found={}
    for cat in categories:
        names=[str(x.get('name') or x.get('abbreviation') or '') for x in cat.get('labels',[]) if isinstance(x,dict)]
        if not names:names=[str(x) for x in cat.get('labels',[])]
        vals=cat.get('totals',[]) or cat.get('stats',[])
        if len(names)!=len(vals):continue
        raw=dict(zip(names,vals))
        for field,options in [('ppg',['avgPoints','pointsPerGame','PTS']),('rpg',['avgRebounds','reboundsPerGame','REB']),('apg',['avgAssists','assistsPerGame','AST'])]:
            for k in options:
                if k in raw and nfloat(raw[k]) is not None:found[field]=nfloat(raw[k]);break
    return found

def locate_last_game(url,name):
    """For Presto profile gamelog tables. Blank if parsed values/date cannot be trusted."""
    try: tables=pd.read_html(io.StringIO(download(url)))
    except Exception:return {}
    for t in tables:
        frame=flatten_header(t)
        cols={norm(c):c for c in frame.columns}
        datecol=next((v for k,v in cols.items() if k.startswith('date')),None)
        oppcol=next((v for k,v in cols.items() if 'opponent' in k),None)
        ptscol=next((v for k,v in cols.items() if k in ('pts','points')),None)
        if None in (datecol,oppcol,ptscol):continue
        valid=[]
        for _,r in frame.iterrows():
            d=pd.to_datetime(str(r[datecol]),errors='coerce')
            pts=nfloat(r[ptscol])
            if pd.notna(d) and pts is not None and d.year==2026 and d.month>=10:
                valid.append((d,r,pts))
        if not valid:continue
        d,r,pts=max(valid,key=lambda q:q[0]);return {'lastDate':d.strftime('%Y-%m-%d'),'lastAgainst':str(r[oppcol]),'lastPts':pts,'lastSource':url}
    return {}

def roster_names(url):
    soup=BeautifulSoup(download(url),'html.parser')
    return norm(soup.get_text(' ',strip=True))

def update_player(p,roster2026=None):
    p=p.copy();updated=[];errors=[];name=p['name'];team=p.get('team','')
    # Verify returner against live official Butler roster; do not infer destination of others.
    if p['status']=='returning' and roster2026 and norm(name) not in roster2026:
        p['status']='unverified';p['team']='';updated.append('returner no longer on current roster')
    if name in ESPN:
        try:
            result=espn_stats(ESPN[name]);
            if result:p.update(result);updated.append('ESPN season averages')
            else:errors.append('ESPN statistics schema not recognized')
        except Exception as e:errors.append('ESPN unavailable: '+type(e).__name__)
    if team in TEAMSTAT:
        try:
            result=sidearm_season(TEAMSTAT[team],name)
            if result:p.update({k:v for k,v in result.items() if v is not None});updated.append('school season stats')
        except Exception as e:errors.append('school stats unavailable: '+type(e).__name__)
    if team in ('University of Tampa','Butler Community College') and p.get('source'):
        try:
            result=presto_season(p['source']) if '/bios/' in p['source'] else {}
            if result:p.update(result);updated.append('school player averages')
            game=locate_last_game(p['source'],name) if '/bios/' in p['source'] else {}
            if game and game['lastDate']>=p.get('lastDate',''):
                p.update(game);updated.append('school gamelog')
        except Exception as e:errors.append('player gamelog unavailable: '+type(e).__name__)
    p['refreshStatus']=', '.join(updated) if updated else 'Kept previously verified snapshot'
    p['warnings']='; '.join(errors)
    return p

if 'data' not in st.session_state:st.session_state.data=[p.copy() for p in SEED]
if 'last_refresh' not in st.session_state:st.session_state.last_refresh='Not refreshed in this session'

st.title('🏀 Butler WBB Alumni Tracker')
st.caption('2025–26 Butler Community College roster → 2026–27 teams • live-source refresh where accessible')
st.info('Refresh attempts public ESPN and official school stats pages. NCAA Division II/PrestoSports sites may block automation or change layouts. No missing stat or school is guessed; a retained number is a dated snapshot, not a live quote.')
a,b,c=st.columns([1,1,2])
with a:
    refresh=st.button('🔄 Refresh from sources',type='primary',use_container_width=True)
with b:
    if st.button('Restore original research',use_container_width=True):
        st.session_state.data=[p.copy() for p in SEED];st.session_state.last_refresh='Restored snapshot';st.rerun()
with c:st.caption('Last refresh: '+st.session_state.last_refresh)
if refresh:
    try:
        with st.spinner('Checking current Butler roster…'):
            roster2026=roster_names(RETURNERS_URL)
    except Exception:roster2026=None
    revised=[]
    bar=st.progress(0)
    for idx,p in enumerate(st.session_state.data):
        revised.append(update_player(p,roster2026));bar.progress((idx+1)/len(st.session_state.data))
    st.session_state.data=revised
    st.session_state.last_refresh=datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
    st.success('Refresh completed. See each player’s refresh status and warnings before relying on new numbers.')

rows=st.session_state.data
m1,m2,m3,m4=st.columns(4)
m1.metric('2025–26 roster',len(rows));m2.metric('Verified new teams',sum(p['status']=='confirmed' for p in rows));m3.metric('Returned to Butler',sum(p['status']=='returning' for p in rows));m4.metric('Unverified destinations',sum(p['status']=='unverified' for p in rows))
q=st.text_input('Search player or school')
f=st.selectbox('Filter destinations',['All','Confirmed transfers','Returned to Butler','Unverified'])
want={'All':None,'Confirmed transfers':'confirmed','Returned to Butler':'returning','Unverified':'unverified'}[f]
filtered=[p for p in rows if (want is None or p['status']==want) and q.casefold() in (p['name']+' '+p.get('team','')).casefold()]
for p in filtered:
    with st.expander(f"{p['name']}  |  {p.get('team') or 'Team not verified'}",expanded=(len(filtered)==1)):
        st.caption(f"2025–26 Butler: {p['butlerClass']} • Destination: {p['status']}")
        k1,k2,k3=st.columns(3)
        for k,col,title in [('ppg',k1,'Season PPG'),('rpg',k2,'Season RPG'),('apg',k3,'Season APG')]:col.metric(title,p.get(k) if p.get(k) is not None else 'Unverified')
        st.write('**Last verified player game:**', (p.get('lastDate') or 'Unavailable'), 'vs',p.get('lastAgainst') or 'unknown opponent')
        st.write('Points:',p.get('lastPts') if p.get('lastPts') is not None else '—',' | Rebounds:',p.get('lastReb') if p.get('lastReb') is not None else '—',' | Assists:',p.get('lastAst') if p.get('lastAst') is not None else '—')
        st.caption('Refresh: '+p.get('refreshStatus','Initial researched snapshot'))
        if p.get('warnings'):st.warning(p['warnings'])
        if p.get('source'):st.markdown('[Current school / player source]('+p['source']+')')
        if p.get('lastSource'):st.markdown('[Last verified game source]('+p['lastSource']+')')
        with st.popover('✏️ Edit this player'):
            with st.form('f_'+norm(p['name'])):
                team=st.text_input('2026–27 team',p.get('team',''))
                status=st.selectbox('Destination status',['confirmed','returning','unverified'],index=['confirmed','returning','unverified'].index(p['status']))
                source=st.text_input('School profile / roster URL',p.get('source',''))
                vals={}
                for key,label in [('ppg','PPG'),('rpg','RPG'),('apg','APG'),('lastPts','Last game points'),('lastReb','Last game rebounds'),('lastAst','Last game assists')]:
                    vals[key]=st.text_input(label,str(p.get(key)) if p.get(key) is not None else '')
                lastDate=st.text_input('Last game date YYYY-MM-DD',p.get('lastDate',''))
                against=st.text_input('Last opponent',p.get('lastAgainst',''))
                game_source=st.text_input('Game source URL',p.get('lastSource',''))
                if st.form_submit_button('Save player'):
                    try:
                        if any(u and not u.startswith('https://') for u in (source,game_source)):raise ValueError('Use https:// URLs')
                        changed={k:(float(v) if v.strip() else None) for k,v in vals.items()}
                        p.update(changed|{'team':team,'status':status,'source':source,'lastDate':lastDate,'lastAgainst':against,'lastSource':game_source,'refreshStatus':'Manually updated'})
                        st.rerun()
                    except ValueError as err:st.error(str(err))

st.divider()
st.subheader('Export / sources')
frame=pd.DataFrame(rows)
st.download_button('⬇ Download all players as CSV',frame.to_csv(index=False).encode('utf-8'),'butler_wbb_alumni_tracker.csv','text/csv')
st.markdown(f'[Original official roster]({ROSTER_URL}) · [Current Butler roster]({RETURNERS_URL})')
st.caption('The app does not publish personal data, send notifications, or require credentials. Running locally requires Python and internet access. To have a permanent website URL, deploy it to a Streamlit host.')
