/* Daykeeper design-page bridge.
 * Keeps the exported visual pages intact and connects their controls to the local FastAPI app.
 */
(() => {
  'use strict';

  const OWNER_KEY = 'daykeeper.ownerId';
  const PREF_KEY = 'daykeeper.uiPreferences';
  const routes = {
    Overview: '/', 'Voice Assistant': '/assistant', Productivity: '/productivity',
    Reminders: '/reminders', 'Knowledge Base': '/knowledge',
    'Research Center': '/research', Approvals: '/approvals', Settings: '/settings',
  };
  const ownerId = () => {
    const value = Number(localStorage.getItem(OWNER_KEY) || 1);
    return Number.isInteger(value) && value > 0 ? value : 1;
  };
  const readPrefs = () => {
    try { return JSON.parse(localStorage.getItem(PREF_KEY) || '{}'); } catch { return {}; }
  };
  const savePrefs = (value) => localStorage.setItem(PREF_KEY, JSON.stringify(value));
  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
  const text = (node, value) => { if (node) node.textContent = value == null ? '' : String(value); };
  const clean = (value) => String(value ?? '').replace(/\s+/g, ' ').trim();
  const fmtDate = (value, options = undefined) => {
    const date = new Date(value);
    if(Number.isNaN(date.getTime()))return 'Date not set';
    const preference=readPrefs().s4;
    const selected=options||(preference==='12/28/2026'?{month:'2-digit',day:'2-digit',year:'numeric'}:preference==='2026-12-28'?{year:'numeric',month:'2-digit',day:'2-digit'}:{month:'short',day:'numeric'});
    return new Intl.DateTimeFormat(undefined, selected).format(date);
  };
  const fmtTime = (value) => {
    const date = new Date(value);
    if(Number.isNaN(date.getTime()))return '';
    const hourCycle=readPrefs().s5==='24-hour'?'h23':'h12';
    return new Intl.DateTimeFormat(undefined, { hour: 'numeric', minute: '2-digit', hourCycle }).format(date);
  };
  const localDateTimeInZoneToISO = (dateValue, timeValue, timeZone) => {
    const [year, month, day] = dateValue.split('-').map(Number);
    const [hour, minute] = timeValue.split(':').map(Number);
    const desiredUtc = Date.UTC(year, month - 1, day, hour, minute, 0);
    const formatter = new Intl.DateTimeFormat('en-US', {
      timeZone, year: 'numeric', month: '2-digit', day: '2-digit',
      hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23',
    });
    const zoneOffsetAt = (instant) => {
      const parts = Object.fromEntries(formatter.formatToParts(new Date(instant)).map(part => [part.type, part.value]));
      const displayedAsUtc = Date.UTC(Number(parts.year), Number(parts.month) - 1, Number(parts.day), Number(parts.hour), Number(parts.minute), Number(parts.second));
      return displayedAsUtc - instant;
    };
    const first = desiredUtc - zoneOffsetAt(desiredUtc);
    const corrected = desiredUtc - zoneOffsetAt(first);
    return new Date(corrected).toISOString();
  };
  const api = async (path, method = 'GET', body = undefined, withOwner = true) => {
    const url = new URL(path, window.location.origin);
    if (withOwner && !url.searchParams.has('owner_id')) url.searchParams.set('owner_id', String(ownerId()));
    const options = { method, headers: {} };
    if (body instanceof FormData) options.body = body;
    else if (body !== undefined) { options.headers['Content-Type'] = 'application/json'; options.body = JSON.stringify(body); }
    let response;
    try { response = await fetch(url.toString(), options); }
    catch { throw new Error('Cannot connect to Daykeeper API. Start FastAPI on http://127.0.0.1:8000.'); }
    const raw = await response.text();
    let data = null;
    try { data = raw ? JSON.parse(raw) : null; } catch { data = raw; }
    if (!response.ok) {
      const detail = data && typeof data === 'object' ? data.detail : null;
      const message = typeof detail === 'string' ? detail : detail?.message || data?.error?.message;
      throw new Error(message || `Request failed (${response.status}).`);
    }
    return data;
  };
  const el = (tag, cls, value) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (value !== undefined) node.textContent = value;
    return node;
  };
  const button = (label, cls, onClick) => {
    const node = el('button', cls || 'btn', label);
    node.type = 'button';
    node.addEventListener('click', onClick);
    return node;
  };
  const showToast = (message, kind = 'info') => {
    let stack = $('.dk-toast-stack');
    if (!stack) { stack = el('div', 'dk-toast-stack'); document.body.appendChild(stack); }
    const item = el('div', `dk-toast dk-toast-${kind}`, message);
    stack.appendChild(item);
    window.setTimeout(() => item.remove(), 4800);
  };
  const addStyle = () => {
    if ($('#dk-bridge-style')) return;
    const style = el('style'); style.id = 'dk-bridge-style';
    style.textContent = `
      #dc-root{height:100vh!important;min-height:100vh!important}
      .app{min-height:100vh!important}
      .dk-toast-stack{position:fixed;z-index:2147483647;right:20px;bottom:20px;display:grid;gap:8px;max-width:min(420px,calc(100vw - 32px));pointer-events:none}
      .dk-toast{padding:12px 15px;border:1px solid rgba(167,139,250,.35);border-radius:12px;background:rgba(15,18,40,.96);color:#eef0fa;font:13px/1.45 Inter,system-ui,sans-serif;box-shadow:0 12px 36px rgba(0,0,0,.4);backdrop-filter:blur(16px)}
      .dk-toast-success{border-color:rgba(52,211,153,.5)}.dk-toast-error{border-color:rgba(251,113,133,.6)}
      .dk-actions{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}
      .dk-actions button{font:inherit;font-size:11px;padding:5px 9px;border-radius:8px;border:1px solid rgba(167,139,250,.35);background:rgba(124,58,237,.12);color:#e5e7eb;cursor:pointer}
      .dk-actions button:hover{background:rgba(124,58,237,.3)}
      .dk-empty{color:#969dbd;font-size:12px;padding:10px 0}
      .dk-answer{white-space:pre-wrap;line-height:1.55;border:1px solid rgba(167,139,250,.25);border-radius:12px;padding:12px;margin-top:12px;background:rgba(124,58,237,.08);font-size:13px}
      .dk-upload-input{display:none!important}.dk-disabled{opacity:.55;cursor:not-allowed!important}
      .dk-selected{outline:1px solid rgba(34,211,238,.5)}
      @media(max-width:1000px){#dc-root{height:auto!important;min-height:100vh!important}.app{height:auto!important;min-height:100vh!important}}
    `;
    document.head.appendChild(style);
  };
  const routeLinks = () => {
    $$('nav a').forEach((link) => {
      const label = clean(link.querySelector('span')?.textContent || link.textContent);
      if (routes[label]) { link.href = routes[label]; link.target = '_top'; }
    });
    const date = $('header .me');
    if (date) {
      const dateText = $$('header *').find((node) => node.children.length === 0 && /Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday/.test(node.textContent || ''));
      if (dateText) text(dateText, new Intl.DateTimeFormat(undefined, { weekday: 'long', month: 'short', day: 'numeric', year: 'numeric' }).format(new Date()));
    }
  };
  const empty = (container, message) => {
    if (!container) return;
    container.replaceChildren(el('div', 'dk-empty', message));
  };
  const headingSection = (root, heading) => {
    const h = $$('h2', root).find((node) => clean(node.textContent).toLowerCase().startsWith(heading.toLowerCase()));
    return h?.parentElement || null;
  };
  const ulAfterHeading = (root, heading) => {
    const h = $$('h2', root).find((node) => clean(node.textContent).toLowerCase().startsWith(heading.toLowerCase()));
    return h?.nextElementSibling?.tagName === 'UL' ? h.nextElementSibling : null;
  };

  async function loadOverview() {
    const results = await Promise.allSettled([
      api('/api/tasks'), api('/api/reminders'), api('/api/approvals?limit=30'),
      api('/api/documents'), api('/api/notes'), api('/api/memories'),
      api('/api/notifications?limit=8'), api('/api/schedule'), api('/api/conversations'), api('/health', 'GET', undefined, false),
    ]);
    const val = (i, key) => results[i].status === 'fulfilled' ? (results[i].value?.[key] || []) : [];
    const tasks = val(0, 'tasks').filter(x => !['completed', 'cancelled'].includes(x.status));
    const reminders = val(1, 'reminders').filter(x => x.status === 'scheduled').sort((a,b) => new Date(a.due_at)-new Date(b.due_at));
    const approvals = val(2, 'approvals').filter(x => ['pending','edit_requested'].includes(x.status));
    const documents = val(3, 'documents'); const notes = val(4, 'notes'); const memories = val(5, 'memories');
    const notifications = val(6, 'notifications'); const schedule = val(7, 'schedule').sort((a,b) => new Date(a.planned_start)-new Date(b.planned_start));
    const conversations = val(8, 'conversations'); const health = results[9].status === 'fulfilled';
    const cards = $$('.dash .cards .card');
    [[tasks.length, `${tasks.filter(t=>t.priority==='high').length} high priority`], [reminders.length, reminders[0] ? `Next at ${fmtTime(reminders[0].due_at)}` : 'No upcoming reminders'], [documents.length+notes.length+memories.length, `${documents.length} documents · ${notes.length} notes`], [approvals.length, 'Waiting for your review']].forEach(([n,sub],i)=>{if(cards[i]){text($('strong',cards[i]),n);text($('small',cards[i]),sub);}});
    const taskSection = headingSection($('main'), 'TODAY’S PRIORITIES');
    if (taskSection) {
      const old = $$('.task', taskSection); const template = old[0]?.cloneNode(true);
      taskSection.querySelectorAll('.task').forEach(n=>n.remove());
      if (!tasks.length) taskSection.appendChild(el('div','dk-empty','No open tasks. Add one in Productivity.'));
      tasks.slice(0,5).forEach(task=>{
        const row = template ? template.cloneNode(true) : el('div','task');
        row.replaceChildren();
        const p = el('span', `pri ${task.priority==='high'?'hi':task.priority==='low'?'lo':'md'}`, task.priority || 'medium');
        const title = el('span','',task.title);
        const bar = el('span','bar'); const fill = el('i'); fill.style.width = task.status==='completed' ? '100%' : '0%'; bar.appendChild(fill);
        row.append(p,title,bar,el('small','',task.status==='completed'?'100%':'Open'),el('small','',task.due_at?fmtTime(task.due_at):'No due time'));
        taskSection.appendChild(row);
      });
    }
    const scheduleSection = headingSection($('main'),'UPCOMING SCHEDULE');
    if(scheduleSection){const tl=$('.tl',scheduleSection); if(tl){tl.querySelectorAll('.ev').forEach(n=>n.remove());schedule.slice(0,5).forEach((item,i)=>{const task=val(0,'tasks').find(t=>t.id===item.task_id);const ev=el('div','ev');ev.style.left=`${Math.min(85,i*19)}%`;ev.style.width='18%';ev.append(el('small','',fmtTime(item.planned_start)),document.createTextNode(task?.title||`Task #${item.task_id}`));tl.appendChild(ev);});}}
    const activity = headingSection($('main'),'RECENT AI ACTIVITY');
    if(activity){const rows=$$('.row',activity);rows.forEach((row,i)=>{const n=notifications[i];if(n){const span=$('span',row);text(span,n.title);text($('small',row),fmtTime(n.created_at));}else row.remove();});}
    const knowledge = headingSection($('main'),'KNOWLEDGE INSIGHTS');
    if(knowledge){const rows=$$('.row',knowledge);const items=[...documents.slice(0,3).map(d=>({name:d.filename,when:'Document'})),...notes.slice(0,3).map(n=>({name:n.title,when:'Note'}))];rows.forEach((row,i)=>{if(items[i]){text($('span',row),items[i].name);text($('small',row),items[i].when);}else row.remove();});}
    const todayAside=$('aside');
    if(todayAside){
      const agenda=ulAfterHeading(todayAside,'TODAY’S AGENDA'); if(agenda){agenda.replaceChildren();schedule.slice(0,5).forEach(item=>{const task=val(0,'tasks').find(t=>t.id===item.task_id);const li=el('li');const dot=el('b');const div=el('div','',`${fmtTime(item.planned_start)} · ${task?.title||`Task #${item.task_id}`}`);li.append(dot,div);agenda.appendChild(li);});if(!schedule.length)empty(agenda,'No scheduled blocks yet.');}
      const rlist=ulAfterHeading(todayAside,'UPCOMING REMINDERS');if(rlist){rlist.replaceChildren();reminders.slice(0,4).forEach(r=>{const li=el('li');li.append(el('b'),el('div','',`${r.title} · ${fmtTime(r.due_at)}`));rlist.appendChild(li);});if(!reminders.length)empty(rlist,'No upcoming reminders.');}
      const clist=ulAfterHeading(todayAside,'RECENT CONVERSATIONS');if(clist){clist.replaceChildren();conversations.slice(0,4).forEach(c=>{const li=el('li');const a=el('a','',c.title||`Conversation ${c.id}`);a.href=`/assistant?conversation_id=${c.id}`;a.target='_top';li.append(el('b'),a);clist.appendChild(li);});if(!conversations.length)empty(clist,'No conversations yet.');}
      const status=$('.stat p',todayAside);if(status){const label=[...status.childNodes].find(n=>n.nodeType===Node.TEXT_NODE);if(label)label.textContent=health?'Ready when you are':'Backend unavailable';}
      const talk=$('.talk',todayAside);if(talk)talk.addEventListener('click',()=>window.top.location.href='/assistant');
    }
    if(!health) showToast('Daykeeper API is offline. Start FastAPI to load live workspace data.','error');
  }

  async function loadReminders() {
    const [rResult,sResult] = await Promise.allSettled([api('/api/reminders'),api('/api/reminders/settings')]);
    const reminders = rResult.status==='fulfilled' ? (rResult.value.reminders||[]) : [];
    const settings = sResult.status==='fulfilled' ? sResult.value : null;
    if(settings){
      const z=$('#z'); if(z){[...z.options].forEach(o=>{o.value=o.textContent.includes('UTC')&&!o.textContent.includes('Karachi')?'UTC':'Asia/Karachi';});const tz=settings.timezone||'Asia/Karachi';const opt=[...z.options].find(o=>o.value===tz);if(opt)z.value=opt.value;}
      const quiet=$('.quiet');if(quiet){const lines=$$('p,small,span',quiet);const target=lines.find(n=>/10:00 PM|No notifications/.test(n.textContent||''));if(target)text(target,settings.quiet_hours_enabled?`${settings.quiet_hours_start||'22:00'} – ${settings.quiet_hours_end||'07:00'} · ${settings.timezone}`:'Quiet hours are disabled');}
    }
    const active=reminders.filter(r=>r.status==='scheduled');
    const today=new Date();const dueToday=active.filter(r=>new Date(r.due_at).toDateString()===today.toDateString()).length;
    const recurring=active.filter(r=>Boolean(r.recurrence_rule)).length;
    const completed=reminders.filter(r=>r.status==='completed').length;
    const cards=$$('.cards .card');[[active.length,active[0]?`Next at ${fmtTime(active[0].due_at)}`:'No upcoming reminders'],[dueToday,'Due today'],[recurring,'Active recurring'],[completed,'Completed reminders']].forEach(([n,s],i)=>{if(cards[i]){text($('strong',cards[i]),n);text($('small',cards[i]),s);}});
    const timeline=$('.rg .box');const section=$$('.rg .box').find(x=>clean($('h2',x)?.textContent).startsWith('REMINDER TIMELINE'));
    if(section){$$('.tli',section).forEach(n=>n.remove());
      reminders.sort((a,b)=>new Date(a.due_at)-new Date(b.due_at)).slice(0,8).forEach(item=>{
        const row=el('div',`tli ${item.status==='completed'?'done':item.status==='scheduled'?'next':''}`);row.dataset.id=item.id;
        const when=el('div','when',fmtTime(item.due_at));when.appendChild(el('small','',fmtDate(item.due_at,{weekday:'short',month:'short',day:'numeric'})));
        const node=el('div','node');node.appendChild(el('i'));
        const rc=el('div','rc');const header=el('div');header.append(el('span',item.status==='completed'?'done':'',item.title));const statusClass=item.status==='completed'?'lo':item.status==='cancelled'?'hi':'md';header.append(el('span',`pri ${statusClass}`,item.status));rc.append(header,el('small','',`${item.channel||'desktop'}${item.recurrence_rule?' · '+item.recurrence_rule.replaceAll(';',' · '):''}`));
        if(item.status==='scheduled'){
          const actions=el('div','dk-actions');
          actions.append(button('Snooze 10m','',()=>reminderAction(item.id,'snooze')),
            button('Edit','',()=>editReminder(item)),
            button('Reschedule','',()=>rescheduleReminder(item)),button('Cancel','',()=>cancelReminder(item.id)));
          rc.appendChild(actions);
        }
        row.append(when,node,rc);section.appendChild(row);
      });
      if(!reminders.length)section.appendChild(el('div','dk-empty','No reminders saved yet. Create one using the form.'));
    }
    const form=$('.box.form');
    if(form){
      const save=$('button.create',form); if(save && !save.dataset.bound){save.dataset.bound='1';save.addEventListener('click',async()=>{
        const title=$('#t')?.value.trim();const date=$('#d')?.value;const time=$('#h')?.value;
        if(!title||!date||!time){showToast('Enter a reminder title, date and time.','error');return;}
        const recurrence=['none','daily','weekly','monthly'][Math.max(0,$$('input[name="rec"]',form).findIndex(i=>i.checked))]||'none';
        const channelChecks=$$('input[name="ch"]',form);const inApp=channelChecks[0]?.checked;const voice=channelChecks[1]?.checked;const email=channelChecks[2]?.checked;
        if(voice||email)showToast('Voice and email reminder delivery are not implemented by this backend. Using a supported delivery channel.','info');
        const channel=inApp?'in_app':(settings?.default_channel||'desktop');const timezone=$('#z')?.value||settings?.timezone||'Asia/Karachi';
        try{await api('/api/reminders','POST',{title,due_at:localDateTimeInZoneToISO(date,time,timezone),timezone,recurrence_rule:recurrence==='none'?null:`FREQ=${recurrence.toUpperCase()};INTERVAL=1`,channel});showToast('Reminder saved.','success');$('#t').value='';await loadReminders();}
        catch(err){showToast(err.message,'error');}
      });}
      const voice=$('button.create', $('.ph')||document);if(voice&&clean(voice.textContent).includes('Speak')&&!voice.dataset.bound){voice.dataset.bound='1';voice.addEventListener('click',()=>{if(reminderRecorder&&reminderRecorder.state==='recording')reminderRecorder.stop();else void startReminderVoice(voice);});}
    }
    $$('.quiet').forEach(q=>q.addEventListener('click',()=>window.top.location.href='/settings#notifications'));
    if(rResult.status==='rejected')showToast(rResult.reason.message,'error');
  }
  async function reminderAction(id, action){try{await api(`/api/reminders/${id}/${action}`,'POST',action==='snooze'?{minutes:10}:undefined);showToast('Reminder updated.','success');await loadReminders();}catch(err){showToast(err.message,'error');}}
  async function cancelReminder(id){if(!window.confirm('Cancel this reminder?'))return;await reminderAction(id,'cancel');}
  async function editReminder(item){const title=window.prompt('Update reminder title',item.title||'');if(title===null)return;if(!title.trim()){showToast('Reminder title cannot be empty.','error');return;}const message=window.prompt('Update reminder details (optional)',item.message||'');if(message===null)return;try{await api(`/api/reminders/${item.id}`,'PATCH',{title:title.trim(),message:message.trim()||null});showToast('Reminder saved.','success');await loadReminders();}catch(err){showToast(err.message,'error');}}
  async function rescheduleReminder(item){const current=new Date(item.due_at);const value=window.prompt('New date and time (YYYY-MM-DDTHH:mm)',`${current.getFullYear()}-${String(current.getMonth()+1).padStart(2,'0')}-${String(current.getDate()).padStart(2,'0')}T${String(current.getHours()).padStart(2,'0')}:${String(current.getMinutes()).padStart(2,'0')}`);if(!value)return;try{await api(`/api/reminders/${item.id}`,'PATCH',{due_at:new Date(value).toISOString()});showToast('Reminder rescheduled.','success');await loadReminders();}catch(err){showToast(err.message,'error');}}

  let reminderStream=null, reminderRecorder=null, reminderChunks=[];
  async function startReminderVoice(buttonNode){
    if(!navigator.mediaDevices?.getUserMedia||!window.MediaRecorder){showToast('This browser does not support microphone recording.','error');return;}
    try{
      reminderStream=await getConfiguredAudioStream();
      reminderChunks=[];
      const formats=['audio/webm;codecs=opus','audio/webm','audio/mp4','audio/ogg;codecs=opus'];
      const mime=formats.find(type=>MediaRecorder.isTypeSupported(type));
      reminderRecorder=mime?new MediaRecorder(reminderStream,{mimeType:mime}):new MediaRecorder(reminderStream);
      reminderRecorder.ondataavailable=event=>{if(event.data.size)reminderChunks.push(event.data);};
      reminderRecorder.onstop=()=>{
        const recordedType=reminderRecorder?.mimeType||mime||'audio/webm';
        const blob=new Blob(reminderChunks,{type:recordedType});
        reminderChunks=[];reminderRecorder=null;
        reminderStream?.getTracks().forEach(track=>track.stop());reminderStream=null;
        buttonNode.textContent='Speak a Reminder';
        if(blob.size>1200)void processReminderVoice(blob,recordedType);
        else showToast('No speech was captured. Try again.','error');
      };
      reminderRecorder.start();
      buttonNode.textContent='Stop & Create Reminder';
      showToast('Listening. Click the button again when you have finished speaking.','info');
    }catch(error){
      reminderStream?.getTracks().forEach(track=>track.stop());reminderStream=null;reminderRecorder=null;
      buttonNode.textContent='Speak a Reminder';
      showToast(error.message||'Microphone permission was denied.','error');
    }
  }
  async function processReminderVoice(blob,mime){
    try{
      showToast('Transcribing your reminder…','info');
      const form=new FormData();const extension=mime.includes('mp4')?'mp4':mime.includes('ogg')?'ogg':'webm';
      form.append('audio',blob,`daykeeper-reminder.${extension}`);form.append('language',readPrefs().s12==='Urdu'?'ur':'en');
      const transcriptResult=await api('/api/voice/transcribe','POST',form,false);
      const transcript=transcriptResult.transcript?.trim();
      if(!transcript){showToast('No speech was recognized.','error');return;}
      const timezone=$('#z')?.value||'Asia/Karachi';
      let result=await api('/api/reminders/from-text','POST',{text:`${transcript}. Interpret dates and times in the ${timezone} timezone.`});
      if(result.needs_clarification){
        const answer=window.prompt(result.question||'Please provide the exact date and time.');
        if(answer===null||!answer.trim()){showToast('Reminder not created. Add the missing date or time and try again.','info');return;}
        result=await api('/api/reminders/from-text','POST',{text:`${transcript}. ${answer}. Interpret dates and times in the ${timezone} timezone.`});
      }
      if(result.created){showToast('Reminder created from your voice.','success');await loadReminders();}
      else showToast(result.question||result.error||'The reminder could not be created from that recording.','error');
    }catch(error){showToast(error.message,'error');}
  }

  async function loadKnowledge() {
    const results=await Promise.allSettled([api('/api/documents'),api('/api/notes'),api('/api/memories'),api('/api/conversations'),api('/api/research/jobs?limit=30')]);
    const docs=results[0].status==='fulfilled'?(results[0].value.documents||[]):[];
    const notes=results[1].status==='fulfilled'?(results[1].value.notes||[]):[];
    const memories=results[2].status==='fulfilled'?(results[2].value.memories||[]):[];
    const conversations=results[3].status==='fulfilled'?(results[3].value.conversations||[]):[];
    const jobs=results[4].status==='fulfilled'?(results[4].value.jobs||[]):[];
    const counts=[docs.length,notes.length,memories.length,conversations.length,jobs.length];
    $$('.cts .ct').forEach((b,i)=>{const label=clean(b.textContent).replace(/\d+$/,'').trim();const n=el('b','',counts[i]??0);const existing=$('b',b);if(existing)existing.replaceWith(n);else b.appendChild(n);b.dataset.kind=['documents','notes','memories','conversations','reports'][i];if(!b.dataset.bound){b.dataset.bound='1';b.addEventListener('click',()=>{ $$('.ct').forEach(x=>x.classList.remove('sel'));b.classList.add('sel');renderKnowledgeLibrary(b.dataset.kind,docs,notes,memories,conversations,jobs);});}});
    renderKnowledgeLibrary('documents',docs,notes,memories,conversations,jobs);
    const saved=$('.rs');if(saved){saved.replaceChildren();[...notes.slice(0,2).map(n=>({title:n.title,type:'Note'})),...docs.slice(0,2).map(d=>({title:d.filename,type:'Document'})),...conversations.slice(0,1).map(c=>({title:c.title,type:'Conversation'}))].forEach(item=>{const row=el('div');row.append(el('strong','',item.title),el('small','',item.type));saved.appendChild(row);});if(!saved.children.length)empty(saved,'Nothing saved recently.');}
    const buttons=$$('.acts button');const rebuild=buttons.find(b=>clean(b.textContent).includes('Rebuild'));
    if(rebuild&&!rebuild.dataset.bound){rebuild.dataset.bound='1';rebuild.addEventListener('click',async()=>{rebuild.disabled=true;try{const result=await api('/api/knowledge-base/reindex','POST',{});showToast(`Knowledge index rebuilt (${result.indexed_chunks??'done'} chunks).`,'success');}catch(err){showToast(err.message,'error');}finally{rebuild.disabled=false;}});}
    const uploadButton=buttons.find(b=>clean(b.textContent).includes('Upload'));
    const drop=$('.drop');
    if(uploadButton||drop){const input=el('input','dk-upload-input');input.type='file';input.accept='.pdf,.docx,.txt';input.multiple=true;document.body.appendChild(input);const start=()=>input.click();if(uploadButton&&!uploadButton.dataset.bound){uploadButton.dataset.bound='1';uploadButton.addEventListener('click',start);}if(drop&&!drop.dataset.bound){drop.dataset.bound='1';drop.addEventListener('click',start);drop.addEventListener('dragover',e=>{e.preventDefault();drop.classList.add('dk-selected');});drop.addEventListener('dragleave',()=>drop.classList.remove('dk-selected'));drop.addEventListener('drop',e=>{e.preventDefault();drop.classList.remove('dk-selected');uploadFiles([...e.dataTransfer.files]);});}input.addEventListener('change',()=>uploadFiles([...input.files]));}
    const search=$('.sr input');const searchBtn=$('.sr button');const runSearch=()=>searchKnowledge(search?.value||'');if(searchBtn&&!searchBtn.dataset.bound){searchBtn.dataset.bound='1';searchBtn.addEventListener('click',runSearch);}if(search&&!search.dataset.bound){search.dataset.bound='1';search.addEventListener('keydown',e=>{if(e.key==='Enter')runSearch();});}
    const ask=$('button.talk');if(ask&&!ask.dataset.bound){ask.dataset.bound='1';ask.addEventListener('click',async()=>{const selected=window.dkSelectedDocument;if(!selected){showToast('Select a document first.','info');return;}const q=search?.value.trim()||`Summarize ${selected.filename||selected.title}`;try{ask.disabled=true;const result=await api('/api/knowledge-base/ask','POST',{query:q,top_k:5});showKnowledgeAnswer(result);showToast('Answer generated from your knowledge base.','success');}catch(err){showToast(err.message,'error');}finally{ask.disabled=false;}});}
  }
  function renderKnowledgeLibrary(kind,docs,notes,memories,conversations,jobs){
    const lib=$('.lib');if(!lib)return;lib.replaceChildren();let items=[];
    if(kind==='documents')items=docs.map(d=>({kind,id:d.id,title:d.filename,sub:d.content_type||'Document',meta:'Uploaded document'}));
    if(kind==='notes')items=notes.map(n=>({kind,id:n.id,title:n.title,sub:'Saved note',meta:'Note'}));
    if(kind==='memories')items=memories.map(m=>({kind,id:m.id,title:m.title,sub:m.category||'Saved memory',meta:'Memory'}));
    if(kind==='conversations')items=conversations.map(c=>({kind,id:c.id,title:c.title,sub:'Conversation',meta:'Conversation'}));
    if(kind==='reports')items=jobs.map(j=>({kind,id:j.id,title:j.query,sub:j.status,meta:'Research report'}));
    window.dkSelectedDocument=items[0]||null;
    items.slice(0,10).forEach((item,i)=>{const row=el('div',`dc ${i===0?'sel':''}`);row.dataset.id=item.id;row.append(el('span','chip','▤'),el('p','',item.title),el('small','',item.sub),el('small','',item.meta),el('small','ok', '● Available'));row.addEventListener('click',()=>{ $$('.dc').forEach(n=>n.classList.remove('sel'));row.classList.add('sel');window.dkSelectedDocument=item;const h=$('aside h3');text(h,item.title);const detail=$('aside dl');if(detail)text(detail,`${item.meta} · ${item.sub}`);});lib.appendChild(row);});
    if(!items.length)empty(lib,`No ${kind} saved yet.`);
  }
  async function uploadFiles(files){for(const file of files){const ext=file.name.split('.').pop().toLowerCase();if(!['pdf','docx','txt'].includes(ext)){showToast(`${file.name}: only PDF, DOCX and TXT are supported.`,'error');continue;}const form=new FormData();form.append('file',file);try{await api('/api/documents/upload','POST',form);showToast(`${file.name} uploaded.`,'success');}catch(err){showToast(err.message,'error');}}await loadKnowledge();}
  async function searchKnowledge(query){if(!query.trim()){showToast('Enter a search phrase first.','info');return;}try{const result=await api('/api/knowledge-base/search','POST',{query,top_k:5});const panel=$$('.box').find(x=>clean($('h2',x)?.textContent).startsWith('AI SEARCH RESULTS'));if(panel){const h=$('h2',panel);panel.replaceChildren(h);(result.matches||[]).forEach(match=>{const hit=el('div','hit');hit.append(el('p','',match.text||match.content||match.passage||''),el('small','',`${match.source_title||match.filename||'Source'} · ${match.page_number?'Page '+match.page_number+' · ':''}${match.source_type||''}`));panel.appendChild(hit);});if(!result.matches?.length)panel.appendChild(el('div','dk-empty','No matching passages were found.'));}showToast(`${result.total_matches||0} matches found.`,'success');}catch(err){showToast(err.message,'error');}}
  function showKnowledgeAnswer(result){const aside=$('aside');if(!aside)return;let panel=$('.dk-answer',aside);if(!panel){panel=el('div','dk-answer');aside.appendChild(panel);}text(panel,result.answer||result.response||'No answer was returned.');}

  async function loadResearch(){
    const result=await api('/api/research/jobs?limit=30');const jobs=result.jobs||[];const list=$('.rz');
    if(list){const existing=$$('.job',list);const template=existing[0]?.cloneNode(true);existing.forEach(n=>n.remove());jobs.forEach((job,i)=>{const row=template?template.cloneNode(true):el('div','job');row.className=`job ${i===0?'on':''}`;row.dataset.id=job.id;const strong=$('strong',row);text(strong,job.query);const tag=$('.tag',row);text(tag,(job.status||'created').replaceAll('_',' '));const smalls=$$('small',row);if(smalls[0])text(smalls[0],`Created ${fmtDate(job.created_at)}`);if(smalls[1])text(smalls[1],`${job.status==='completed'||job.status==='approved'?'100':'—'}% · ${job.source_count??0} sources`);row.addEventListener('click',()=>openResearchJob(job.id));list.appendChild(row);});if(!jobs.length)empty(list,'No research jobs yet. Start one using the research bar.');}
    const input=$('.sr input');const start=$('.sr button');if(start&&!start.dataset.bound){start.dataset.bound='1';start.addEventListener('click',()=>createResearch(input?.value||''));}if(input&&!input.dataset.bound){input.dataset.bound='1';input.dataset.bound='1';input.addEventListener('keydown',e=>{if(e.key==='Enter')createResearch(input.value);});}
    const approve=$$('button').find(b=>clean(b.textContent)==='Approve report');if(approve&&!approve.dataset.bound){approve.dataset.bound='1';approve.addEventListener('click',()=>decideResearch(true));}
    const request=$$('button').find(b=>clean(b.textContent)==='Request changes');if(request&&!request.dataset.bound){request.dataset.bound='1';request.addEventListener('click',()=>decideResearch(false,true));}
    if(jobs[0])await openResearchJob(jobs[0].id);
  }
  let selectedResearch=null;
  async function openResearchJob(id){try{selectedResearch=await api(`/api/research/jobs/${id}`);const job=selectedResearch;const report=$$('.box').find(x=>clean($('h2',x)?.textContent).startsWith('REPORT PREVIEW'));if(report){const h=$('h2',report);report.replaceChildren(h);const body=el('div','drf');body.append(el('small','tag',String(job.status||'').replaceAll('_',' ').toUpperCase()),el('h3','',job.query));const content=job.report_markdown||job.error||'No report has been generated yet.';body.append(el('pre','',content));report.appendChild(body);}const sources=$$('.src');sources.forEach((row,i)=>{const source=job.sources?.[i];if(!source){row.remove();return;}text($('strong',row)||$('b',row),source.title);text($('small',row),`${source.source_type||'Source'} · ${source.publication_date||'date unavailable'}`);});showToast(`Loaded research job #${id}.`,'success');}catch(err){showToast(err.message,'error');}}
  async function createResearch(query){if(query.trim().length<10){showToast('Enter a research question with at least 10 characters.','error');return;}const btn=$('.sr button');if(btn)btn.disabled=true;try{selectedResearch=await api('/api/research/jobs','POST',{query:query.trim(),max_sources:8,include_web:true,include_academic:true,require_approval:true});showToast('Research report generated and saved for review.','success');if($('.sr input'))$('.sr input').value='';await loadResearch();if(selectedResearch?.id)await openResearchJob(selectedResearch.id);}catch(err){showToast(err.message,'error');}finally{if(btn)btn.disabled=false;}}
  async function decideResearch(approved,edit=false){if(!selectedResearch)return;const note=edit?(window.prompt('What should be changed in this report?','Please revise the report and strengthen its supporting evidence.')||'Please revise the report.'):approved?'Approved from Research Center.':'Rejected from Research Center.';try{const id=selectedResearch.id;if(selectedResearch.approval_request_id){await api(`/api/approvals/${selectedResearch.approval_request_id}/decision`,'POST',{decision:edit?'edit_requested':approved?'approve':'reject',note});}else{await api(`/api/research/jobs/${id}/approval`,'POST',{approved:!!approved});}showToast(edit?'Change request sent.':approved?'Report approved.':'Report rejected.', 'success');await openResearchJob(id);await loadResearch();}catch(err){showToast(err.message,'error');}}

  async function loadApprovals(){
    const [a,n]=await Promise.all([api('/api/approvals?limit=50'),api('/api/notifications?limit=50')]);const approvals=a.approvals||[];const notifications=n.notifications||[];
    const pending=approvals.filter(x=>['pending','edit_requested'].includes(x.status));const past=approvals.filter(x=>!['pending','edit_requested'].includes(x.status));
    const cards=$$('.cards .card');[[pending.length,'Waiting for your decision'],[past.filter(x=>['approved','completed'].includes(x.status)).length,'Resolved approvals'],[past.filter(x=>x.status==='rejected').length,'Rejected approvals'],[approvals.filter(x=>x.status==='pending').length,'Need your review']].forEach(([v,s],i)=>{if(cards[i]){text($('strong',cards[i]),v);text($('small',cards[i]),s);}});
    const queue=$('.aq .box');if(queue){const h=$('h2',queue);const old=$$('.ask',queue);const tpl=old[0]?.cloneNode(true);old.forEach(n=>n.remove());pending.forEach((item,i)=>{const row=tpl?tpl.cloneNode(true):el('div','ask');row.dataset.id=item.id;row.className=`ask ${i===0?'on':''}`;text($('strong',row),item.title);const smalls=$$('small',row);if(smalls[0])text(smalls[0],item.description||item.action_type||'Action needs review');if(smalls[1])text(smalls[1],`${fmtDate(item.requested_at)} · ${item.action_type||'Action'}`);const risk=$('.pri',row);if(risk)text(risk, item.risk_level?`${item.risk_level} risk`:'Pending');$$('button',row).forEach(b=>{const action=clean(b.textContent).toLowerCase();b.addEventListener('click',async e=>{e.stopPropagation();await approvalDecision(item.id,action==='approve'?'approve':action==='reject'?'reject':'edit_requested');});});row.addEventListener('click',()=>openApproval(item.id));queue.appendChild(row);});if(!pending.length){queue.appendChild(el('div','dk-empty','No pending approvals.'));}}
    const timeline=$$('.box').find(x=>clean($('h2',x)?.textContent).startsWith('ACTIVITY TIMELINE'));if(timeline){const h=$('h2',timeline);timeline.replaceChildren(h);notifications.slice(0,6).forEach(item=>{const act=el('div','act');act.append(el('small','',fmtTime(item.created_at)),el('span','',item.title||item.message));timeline.appendChild(act);});}
    const dec=$('.dec', $('aside'));if(dec&&!dec.dataset.bound){dec.dataset.bound='1';const bs=$$('button',dec);bs[0]?.addEventListener('click',()=>selectedApproval&&approvalDecision(selectedApproval.id,'approve'));bs[1]?.addEventListener('click',()=>selectedApproval&&approvalDecision(selectedApproval.id,'reject'));bs[2]?.addEventListener('click',()=>selectedApproval&&approvalDecision(selectedApproval.id,'edit_requested'));}
    if(pending[0])await openApproval(pending[0].id);
  }
  let selectedApproval=null;
  async function openApproval(id){try{selectedApproval=await api(`/api/approvals/${id}`);const item=selectedApproval;const aside=$('aside');text($('h3',aside),item.title);const paras=$$('p',aside);if(paras[0])text(paras[0],item.description||'Review the action details before deciding.');const mail=$('.mail',aside);if(mail)text(mail,JSON.stringify(item.payload||{},null,2));const audit=await api(`/api/approvals/${id}/audit`);const history=$$('.box').find(x=>clean($('h2',x)?.textContent).startsWith('AUDIT HISTORY'));if(history){const h=$('h2',history);history.replaceChildren(h);(audit.events||[]).slice(0,8).forEach(event=>{const row=el('div','act');row.append(el('small','',fmtDate(event.created_at||event.timestamp)),el('span','',event.event||event.action||'Approval event'));history.appendChild(row);});}showToast(`Approval #${id} selected.`,'info');}catch(err){showToast(err.message,'error');}}
  async function approvalDecision(id,decision){const note=decision==='edit_requested'?window.prompt('What should be changed?','Please revise this action.')||'Please revise this action.':undefined;try{await api(`/api/approvals/${id}/decision`,'POST',{decision,note});showToast(decision==='approve'?'Approval accepted.':decision==='reject'?'Approval rejected.':'Change request sent.','success');await loadApprovals();}catch(err){showToast(err.message,'error');}}

  async function loadSettings(){
    const [prefsResult,settingsResult,healthResult]=await Promise.allSettled([api('/api/notifications/preferences'),api('/api/reminders/settings'),api('/health','GET',undefined,false)]);
    const prefs=prefsResult.status==='fulfilled'?prefsResult.value:{};const settings=settingsResult.status==='fulfilled'?settingsResult.value:{};const local=readPrefs();
    const assign=(id,value)=>{const node=$(`#${id}`);if(node&&value!==undefined&&value!==null)node.value=String(value);};
    assign('s1',local.displayName||'Ikram');assign('s2',local.workspaceName||'Mir’s Workspace');
    const timezone=$('#s3');if(timezone){[...timezone.options].forEach(o=>{o.value=o.textContent.includes('UTC')&&!o.textContent.includes('Karachi')?'UTC':'Asia/Karachi';});timezone.value=settings.timezone||'Asia/Karachi';}
    const ids={'s15':'in_app_enabled','s16':'reminders_enabled','s17':'research_enabled','s18':'approvals_enabled'};Object.entries(ids).forEach(([id,key])=>{if($(`#${id}`))$(`#${id}`).checked=Boolean(prefs[key]??true);});
    if($('#s19'))$('#s19').checked=Boolean(settings.quiet_hours_enabled);
    ['s4','s5','s6','s9','s10','s11','s12','s13','s14','vol','s20','s21','s22'].forEach(id=>{if(local[id]!==undefined){const node=$(`#${id}`);if(node){if(node.type==='checkbox'||node.type==='radio')node.checked=Boolean(local[id]);else node.value=local[id];}}});
    ['s7','s8'].forEach(name=>{if(local[name]!==undefined){const options=$$(`input[name="${name}"]`);options.forEach(input=>{const label=clean(input.parentElement?.textContent||'');input.checked=label===local[name];});}});
    const quiet=$('#notifications');if(quiet){const f=$$('.f',quiet).find(x=>clean(x.textContent).startsWith('Quiet from'));if(f)text(f,settings.quiet_hours_enabled?`Quiet from ${settings.quiet_hours_start||'22:00'} – ${settings.quiet_hours_end||'07:00'}`:'Quiet hours are disabled');}
    const connections=$('.conn');if(connections){const rows=$$('div',connections).filter(d=>$('i',d));if(rows[0])text($('small',rows[0]),healthResult.status==='fulfilled'?'API responding':'API offline');if(rows[1])text($('small',rows[1]),'Not independently checked');if(rows[2])text($('small',rows[2]),'Configured in .env (not tested)');}
    const save=$$('.acts button').find(b=>clean(b.textContent)==='Save Changes');if(save&&!save.dataset.bound){save.dataset.bound='1';save.addEventListener('click',saveSettings);}
    const discard=$$('.acts button').find(b=>clean(b.textContent)==='Discard');if(discard&&!discard.dataset.bound){discard.dataset.bound='1';discard.addEventListener('click',()=>{loadSettings();showToast('Unsaved preferences reloaded.','info');});}
    const minis=$$('button.mini');minis.forEach(b=>{if(b.dataset.bound)return;b.dataset.bound='1';b.addEventListener('click',async()=>{const label=clean(b.textContent);try{if(label==='Review memory'){const result=await api('/api/memories');const items=result.memories||[];window.alert(items.length?items.map(m=>`${m.title}\n${m.content}`).join('\n\n'):'No saved memories yet.');}else if(label==='Manage'){const result=await api('/api/mcp/tools?workflow=memory').catch(()=>null);window.alert(result?JSON.stringify(result,null,2):'MCP permissions are managed by the backend registry. This page does not expose a permission editor.');}else window.alert('Account profile details are stored locally in this workspace.');}catch(err){showToast(err.message,'error');}});});
  }
  async function saveSettings(){
    const inApp=$('#s15')?.checked??true;const reminders=$('#s16')?.checked??true;const research=$('#s17')?.checked??true;const approvals=$('#s18')?.checked??true;
    const prefs={notifications_enabled:inApp||reminders||research||approvals,in_app_enabled:inApp,reminders_enabled:reminders,research_enabled:research,approvals_enabled:approvals};
    const tz=$('#s3')?.value||'Asia/Karachi';const quiet=$('#s19')?.checked??false;
    const local=readPrefs();['s4','s5','s6','s9','s10','s11','s12','s13','s14','vol','s20','s21','s22'].forEach(id=>{const node=$(`#${id}`);if(node)local[id]=node.type==='checkbox'||node.type==='radio'?node.checked:node.value;});
    ['s7','s8'].forEach(name=>{const chosen=$(`input[name="${name}"]:checked`);local[name]=chosen?clean(chosen.parentElement?.textContent||''):'';});
    local.displayName=$('#s1')?.value||'Ikram';local.workspaceName=$('#s2')?.value||'Mir’s Workspace';savePrefs(local);
    try{await api('/api/notifications/preferences','PATCH',prefs);await api('/api/reminders/settings','PATCH',{timezone:tz,quiet_hours_enabled:quiet});showToast('Settings saved. Preferences supported by the backend have been updated; remaining display preferences are stored locally.','success');await loadSettings();}
    catch(err){showToast(`Local preferences saved, but backend settings failed: ${err.message}`,'error');}
  }

  let voiceStream=null, voiceRecorder=null, voiceChunks=[], voicePaused=false, activeConversation=null, lastAssistant='';
  async function getConfiguredAudioStream(){
    const prefs=readPrefs();const suppress=prefs.s14!==false;
    const constraints={echoCancellation:suppress,noiseSuppression:suppress,autoGainControl:true};
    let stream=await navigator.mediaDevices.getUserMedia({audio:constraints});
    if(prefs.s11==='Headset mic'){
      const devices=await navigator.mediaDevices.enumerateDevices();
      const headset=devices.find(device=>device.kind==='audioinput'&&/headset/i.test(device.label));
      if(headset&&headset.deviceId){stream.getTracks().forEach(track=>track.stop());stream=await navigator.mediaDevices.getUserMedia({audio:{...constraints,deviceId:{exact:headset.deviceId}}});}
      else showToast('A headset microphone was not found. Using the system default microphone.','info');
    }
    return stream;
  }
  window.addEventListener('pagehide',()=>{reminderStream?.getTracks().forEach(track=>track.stop());voiceStream?.getTracks().forEach(track=>track.stop());});
  const voiceStatus=(status,hint)=>{const app=$('.app');if(app)app.dataset.state=status;const label=$('.status');const info=$('.hint');const names={idle:'IDLE',listening:'LISTENING',thinking:'THINKING',speaking:'SPEAKING',paused:'PAUSED'};text(label,names[status]||String(status).toUpperCase());text(info,hint||'Speak naturally. Daykeeper is listening.');$$('.st').forEach(b=>{b.setAttribute('aria-pressed',String(clean(b.textContent).toLowerCase()===status));});};
  async function loadVoice(){
    const [convs,notifications]=await Promise.allSettled([api('/api/conversations'),api('/api/notifications?limit=4')]);
    const recent=convs.status==='fulfilled'?(convs.value.conversations||[]):[];const notices=notifications.status==='fulfilled'?(notifications.value.notifications||[]):[];
    const lists=$$('aside ul');if(lists[0]){lists[0].replaceChildren();recent.slice(0,4).forEach(c=>{const li=el('li');const a=el('a','',c.title||`Conversation ${c.id}`);a.href=`/assistant?conversation_id=${c.id}`;a.target='_top';li.append(el('b'),a);lists[0].appendChild(li);});if(!recent.length)empty(lists[0],'No recent conversations yet.');}
    if(lists[1]){lists[1].replaceChildren();notices.forEach(n=>{const li=el('li');li.append(el('b'),el('div','',n.title||n.message));lists[1].appendChild(li);});if(!notices.length)empty(lists[1],'No assistant activity yet.');}
    const params=new URLSearchParams(window.top.location.search||'');const requested=Number(params.get('conversation_id')||0);activeConversation=recent.find(c=>c.id===requested)?.id||recent[0]?.id||null;
    if(activeConversation){try{const history=await api(`/api/conversations/${activeConversation}/messages`);const messages=history.messages||[];const lastUser=[...messages].reverse().find(m=>m.role==='user');const lastBot=[...messages].reverse().find(m=>m.role==='assistant');if(lastUser)text($('.tr p:nth-of-type(1)'),`“${lastUser.content}”`);if(lastBot){lastAssistant=lastBot.content;text($('.tr p:nth-of-type(2)'),`“${lastBot.content}”`);}}catch{}}
    voiceStatus('idle','Press the orb to speak, or choose Listening below.');
    const mic=$('button.mic');if(mic&&!mic.dataset.bound){mic.dataset.bound='1';mic.addEventListener('click',()=>{if(voiceRecorder&&voiceRecorder.state==='recording')stopAndSendVoice();else startVoice();});}
    $$('.st').forEach(b=>{if(b.dataset.bound)return;b.dataset.bound='1';b.addEventListener('click',async()=>{const state=clean(b.textContent).toLowerCase();if(state==='listening'){await startVoice();}else if(state==='idle'){await endVoice();voiceStatus('idle','Waiting for your next instruction.');}else if(state==='paused'){togglePause();}else if(state==='speaking'){speak(lastAssistant||'Hello. I am Daykeeper, ready to help.');}else voiceStatus('thinking','Daykeeper is processing your request.');});});
    const end=$('button.end');if(end&&!end.dataset.bound){end.dataset.bound='1';end.addEventListener('click',()=>{endVoice();voiceStatus('idle','Conversation ended. Start listening whenever you are ready.');});}
  }
  async function startVoice(){
    if(voiceRecorder&&voiceRecorder.state==='recording'){return;}
    try{voiceStream=await getConfiguredAudioStream();voiceChunks=[];const supported=['audio/webm;codecs=opus','audio/webm','audio/mp4','audio/ogg;codecs=opus'];const mime=supported.find(x=>MediaRecorder.isTypeSupported(x));voiceRecorder=mime?new MediaRecorder(voiceStream,{mimeType:mime}):new MediaRecorder(voiceStream);voiceRecorder.ondataavailable=e=>{if(e.data.size)voiceChunks.push(e.data);};voiceRecorder.onstop=()=>{const type=voiceRecorder?.mimeType||mime||'audio/webm';const blob=new Blob(voiceChunks,{type});voiceChunks=[];voiceRecorder=null;voiceStream?.getTracks().forEach(t=>t.stop());voiceStream=null;if(blob.size>1200)void processVoice(blob,type);else voiceStatus('idle','No speech was captured. Press the orb to try again.');};voiceRecorder.start();voicePaused=false;voiceStatus('listening','Listening… press the orb again to send your voice message.');}
    catch(err){showToast(err.message||'Microphone access was denied.','error');voiceStatus('idle','Check microphone permission in your browser.');}
  }
  function stopAndSendVoice(){if(voiceRecorder&&voiceRecorder.state!=='inactive'){voiceStatus('thinking','Sending your voice message for transcription…');voiceRecorder.stop();}}
  function togglePause(){if(!voiceStream){voiceStatus('paused','No active microphone session. Press Listening to begin.');return;}voicePaused=!voicePaused;voiceStream.getAudioTracks().forEach(track=>track.enabled=!voicePaused);voiceStatus(voicePaused?'paused':'listening',voicePaused?'Microphone paused.':'Listening again.');}
  async function endVoice(){if(voiceRecorder&&voiceRecorder.state!=='inactive'){voiceRecorder.onstop=null;try{voiceRecorder.stop();}catch{};}voiceRecorder=null;voiceStream?.getTracks().forEach(t=>t.stop());voiceStream=null;voiceChunks=[];voicePaused=false;if('speechSynthesis'in window)window.speechSynthesis.cancel();}
  async function processVoice(blob,mime){try{voiceStatus('thinking','Transcribing your voice…');const form=new FormData();const ext=mime.includes('mp4')?'mp4':mime.includes('ogg')?'ogg':'webm';form.append('audio',blob,`daykeeper.${ext}`);form.append('language',readPrefs().s12==='Urdu'?'ur':'en');const transcript=await api('/api/voice/transcribe','POST',form,false);const spoken=transcript.transcript?.trim();if(!spoken){showToast('No speech was recognized.','error');voiceStatus('idle','Try speaking a little closer to the microphone.');return;}text($('.tr p:nth-of-type(1)'),`“${spoken}”`);voiceStatus('thinking','Daykeeper is thinking…');if(!activeConversation){const c=await api('/api/conversations','POST',{title:spoken.slice(0,72)});activeConversation=c.id;}const result=await api('/api/orchestrator/run','POST',{text:spoken,conversation_id:activeConversation});const response=result.response||result.question||'I have completed your request.';lastAssistant=response;text($('.tr p:nth-of-type(2)'),`“${response}”`);if(result.status==='paused_for_approval')showToast('This action is waiting for your approval.','info');voiceStatus('speaking','Daykeeper is responding…');await speak(response);voiceStatus('idle','Response complete. Press the orb to speak again.');}catch(err){showToast(err.message,'error');voiceStatus('idle','The voice turn could not be completed.');}}
  function speak(content){return new Promise(resolve=>{const prefs=readPrefs();if(prefs.s13===false||!('speechSynthesis'in window)||!content){resolve();return;}window.speechSynthesis.cancel();const utterance=new SpeechSynthesisUtterance(content);utterance.lang=prefs.s12==='Urdu'?'ur-PK':'en-US';utterance.volume=Math.max(0,Math.min(1,Number(prefs.vol??70)/100));utterance.onend=resolve;utterance.onerror=resolve;window.speechSynthesis.speak(utterance);});}

  async function init(){
    addStyle();routeLinks();
    const title=document.title.toLowerCase();
    if(title.includes('overview'))await loadOverview().catch(err=>showToast(err.message,'error'));
    else if(title.includes('voice assistant'))await loadVoice().catch(err=>showToast(err.message,'error'));
    else if(title.includes('reminders'))await loadReminders().catch(err=>showToast(err.message,'error'));
    else if(title.includes('knowledge base'))await loadKnowledge().catch(err=>showToast(err.message,'error'));
    else if(title.includes('research center'))await loadResearch().catch(err=>showToast(err.message,'error'));
    else if(title.includes('approvals'))await loadApprovals().catch(err=>showToast(err.message,'error'));
    else if(title.includes('settings'))await loadSettings().catch(err=>showToast(err.message,'error'));
  }

  let attempts=0, booted=false;
  const boot=()=>{
    if(booted)return true;
    if($('.app')){booted=true;void init();return true;}
    return false;
  };
  if(!boot()){
    const observer=new MutationObserver(()=>{if(boot())observer.disconnect();});
    observer.observe(document.documentElement,{childList:true,subtree:true});
    const poll=window.setInterval(()=>{if(boot()||++attempts>100){window.clearInterval(poll);observer.disconnect();}},100);
  }
})();
