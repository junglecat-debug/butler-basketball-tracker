import streamlit as st
import pandas as pd
import requests
import re
from io import StringIO
from datetime import datetime,timezone
st.set_page_config(page_title="Butler WBB Alumni Tracker",layout="wide")
# Verified starting snapshot, Dec 17 2026. Blank values deliberately mean unverified.
PLAYER_DATA=[
('Destiny Smith','Georgia Southwestern State',14.1,3.6,2.4,'2026-12-16','Clayton State',13,5,3,'https://www.gswcanes.com/sports/womens-basketball/stats'),
('Ashley Singhateh','Indiana State',7.8,3.0,4.2,'2026-12-13','Butler University',13,5,3,'https://www.espn.com/womens-college-basketball/player/_/id/5459402/ashley-singhateh'),
('Mya Mayberry','North Florida',1.6,1.7,1.5,'2026-12-16','Texas Tech',6,1,0,'https://www.espn.com/womens-college-basketball/player/_/id/5462283/mya-mayberry'),
('Ilke Zorlukaya','',None,None,None,'','',None,None,None,''),
('Brynnae Johnson','Butler Community College',None,None,None,'','',None,None,None,'https://butlergrizzlies.com/sports/wbkb/2026-27/roster'),
('Sienna Lewis','',None,None,None,'','',None,None,None,''),
('Aliyah Green','',None,None,None,'','',None,None,None,''),
('Rebecca Sexton','',None,None,None,'','',None,None,None,''),
('Elina Syniakova','Midwestern State',7.4,4.2,None,'2026-12-14','Oklahoma Christian',17,7,None,'https://msumustangs.com/sports/womens-basketball/stats/2026-27'),
('Keegan Yarick','Missouri Western State',None,None,None,'','',None,None,None,'https://gogriffons.com/sports/womens-basketball/roster/keegan-yarick/8997'),
('Jalyiah Manuel','',None,None,None,'','',None,None,None,''),
('Kenzie Galliart','University of Tampa',None,None,None,'2026-12-12','Florida Tech',11,0,0,'https://www.tampaspartans.com/sports/wbkb/2026-27/bios/galliart_kenzie_el56')]
FIELDS=['name','team','ppg','rpg','apg','gameDate','opponent','points','rebounds','assists','source']
TEAM_SOURCES={
'Georgia Southwestern State':'https://www.gswcanes.com/sports/womens-basketball/stats',
'Midwestern State':'https://msumustangs.com/sports/womens-basketball/stats/2026-27',
'Missouri Western State':'https://gogriffons.com/sports/womens-basketball/stats/2026-27',
'University of Tampa':'https://www.tampaspartans.com/sports/wbkb/2026-27/bios/galliart_kenzie_el56',
'Butler Community College':'https://www.butlergrizzlies.com/sports/wbkb/2026-27/teams/butlercommunitycollegeks'}

def norm(s):return re.sub(r'[^a-z]','',str(s).lower())
def valid(field,n):
    try:n=float(n)
    except (ValueError,TypeError):return False
    return 0<=n<={'ppg':50,'rpg':25,'apg':20}[field]
def scrape_school(name,team):
    url=TEAM_SOURCES.get(team)
    if not url:return {},'No automated official source configured'
    try:
        req=requests.get(url,timeout=12,headers={'User-Agent':'Mozilla/5.0'});req.raise_for_status()
        if 'tampaspartans' in url:
            from bs4 import BeautifulSoup
            text=BeautifulSoup(req.text,'html.parser').get_text(' ',strip=True)
            result={}
            for k,pat in [('ppg',r'pts/g\s+([\d.]+)'),('rpg',r'reb/g\s+([\d.]+)'),('apg',r'a/g\s+([\d.]+)')]:
                m=re.search(pat,text,re.I)
                if m and valid(k,m.group(1)):result[k]=float(m.group(1))
            return result,'School profile' if result else 'No usable season averages in school profile'
        tables=pd.read_html(StringIO(req.text)); result={}
        for table in tables:
            table.columns=[' '.join(map(str,c)) if isinstance(c,tuple) else str(c) for c in table.columns]
            for _,row in table.iterrows():
                if norm(name) not in norm(' '.join(map(str,list(row)[:3]))):continue
                # Only consume explicitly labeled AVERAGE columns; never raw totals or percentages.
                for key,patterns in [('ppg',[r'PTS.*AVG',r'POINTS PER GAME']),('rpg',[r'REB.*AVG',r'REBOUNDS PER GAME']),('apg',[r'ASSISTS PER GAME'])]:
                    for col in table.columns:
                        if any(re.search(p,col,re.I) for p in patterns) and valid(key,row[col]):result[key]=float(row[col]);break
        return result,'Official school stats' if result else 'No safely identifiable per-game figures'
    except Exception as e:return {},'Source unavailable: '+type(e).__name__

if 'data' not in st.session_state:st.session_state.data=[dict(zip(FIELDS,row)) for row in PLAYER_DATA]
if 'updated' not in st.session_state:st.session_state.updated='Not yet refreshed'
st.title('🏀 Butler Women’s Basketball Alumni Tracker')
st.caption('2025–26 Butler Community College roster → 2026–27 teams')
st.warning('Safety fix: ESPN totals and percentage columns are no longer interpreted as per-game stats. A refresh updates only figures that can be clearly identified in an official school source. Unsupported fields retain a labeled research snapshot.')
if st.button('🔄 Refresh from official school sources',type='primary'):
    notes=[]
    with st.spinner('Checking school pages…'):
        for p in st.session_state.data:
            result,status=scrape_school(p['name'],p['team'])
            if result:p.update(result)
            notes.append(p['name']+': '+status)
    st.session_state.updated=datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
    st.session_state.notes=notes
st.caption('Last refresh attempt: '+st.session_state.updated)
if st.session_state.get('notes'):
    with st.expander('Refresh report'):st.write('\n'.join(st.session_state.notes))
row=st.session_state.data
m1,m2,m3,m4=st.columns(4)
m1.metric('Original roster',len(row));m2.metric('Verified destinations',sum(bool(p['team']) and p['team']!='Butler Community College' for p in row));m3.metric('Returned to Butler',sum(p['team']=='Butler Community College' for p in row));m4.metric('Unverified',sum(not p['team'] for p in row))
search=st.text_input('Search player or new school')
for p in row:
    if search.lower() not in (p['name']+' '+p['team']).lower():continue
    with st.expander(p['name']+' | '+(p['team'] or 'Destination unverified')):
        c1,c2,c3=st.columns(3)
        for col,key,label in [(c1,'ppg','Season PPG'),(c2,'rpg','Season RPG'),(c3,'apg','Season APG')]:col.metric(label,p[key] if p[key] is not None else 'Unverified')
        st.write('Last verified player game:',p['gameDate'] or 'Not verified','vs',p['opponent'] or 'unverified')
        st.write('PTS:',p['points'] if p['points'] is not None else '—','REB:',p['rebounds'] if p['rebounds'] is not None else '—','AST:',p['assists'] if p['assists'] is not None else '—')
        if p['source']:st.markdown('[View source]('+p['source']+')')
        with st.popover('✏️ Edit data'):
            with st.form('edit_'+norm(p['name'])):
                school=st.text_input('Verified school',p['team'])
                pts=st.text_input('PPG',str(p['ppg'] or ''))
                reb=st.text_input('RPG',str(p['rpg'] or ''))
                ast=st.text_input('APG',str(p['apg'] or ''))
                source=st.text_input('Source URL',p['source'])
                if st.form_submit_button('Save'):
                    try:
                        new={'ppg':float(pts) if pts else None,'rpg':float(reb) if reb else None,'apg':float(ast) if ast else None}
                        if any(v is not None and not valid(k,v) for k,v in new.items()):raise ValueError('One per-game value is outside the safe range')
                        if source and not source.startswith('https://'):raise ValueError('Use an HTTPS source')
                        p.update(new);p.update(team=school,source=source);st.rerun()
                    except ValueError as e:st.error(str(e))
st.download_button('⬇️ Export CSV',pd.DataFrame(row).to_csv(index=False).encode(),'butler_wbb_tracker.csv','text/csv')
st.caption('Last verified game lines are dated research, not guaranteed current. School destinations without independent verification remain blank.')
