
    const form=document.querySelector('#advice-form');
    const statusEl=document.querySelector('#form-status');
    const adviceEl=document.querySelector('#advice');
    const confirmation=document.querySelector('#confirmation');
    const confirmBox=document.querySelector('#confirm-box');
    const submitButton=document.querySelector('#submit-request');
    const submitResult=document.querySelector('#submit-result');
    const fields=[...form.querySelectorAll('input,select')];
    let currentPayload=null;
    let submitting=false;
    let reviewSequence=0;
    let matchedEmployee=null;

    const esc=value=>String(value).replace(/[&<>"']/g,char=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
    function setStep(step){
      ['check','review','confirm'].forEach((name,index)=>{
        const element=document.querySelector(`#step-${name}`);
        element.classList.toggle('current',step===index+1);
        element.classList.toggle('done',step>index+1);
      });
    }
    function clearReview(message=''){
      currentPayload=null;
      adviceEl.classList.add('hidden');
      confirmation.classList.add('hidden');
      confirmBox.checked=false;
      submitButton.disabled=true;
      submitResult.innerHTML='';
      setStep(1);
      if(message){statusEl.textContent=message;statusEl.classList.remove('error');}
    }
    async function postJson(url,body){
      const response=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
      let data;
      try{data=await response.json()}catch{throw new Error('The service returned an unreadable response.')}
      if(!response.ok&&response.status!==409&&!data.ok){
        const detail=typeof data.error==='string'?data.error:(data.error?.message||data.message||'The request could not be completed.');
        throw new Error(detail);
      }
      return {response,data};
    }
    fetch('/api/options').then(response=>{
      if(!response.ok)throw new Error('Demo leave types are unavailable.');
      return response.json();
    }).then(data=>{
      const select=document.querySelector('#leave-type');
      select.innerHTML='<option value="">Select a demo leave type</option>'+data.leave_types.map(type=>`<option value="${esc(type)}">${esc(type)}</option>`).join('');
    }).catch(()=>{
      document.querySelector('#leave-type').innerHTML='<option value="">Could not load demo leave types</option>';
      statusEl.textContent='Could not load the sample leave types. Refresh the page and try again.';
      statusEl.classList.add('error');
    });
    fields.forEach(field=>{
      const invalidate=()=>{if(currentPayload){reviewSequence++;clearReview('Details changed. Run the check again before submitting.');}};
      field.addEventListener('input',invalidate);
      field.addEventListener('change',invalidate);
    });
    form.addEventListener('submit',async event=>{
      event.preventDefault();
      const formData=new FormData(form);
      const payload={employee_id:matchedEmployee?.employee_id||'',leave_type:formData.get('leave_type'),start:formData.get('start'),end:formData.get('end')};
      statusEl.classList.remove('error');
      if(!matchedEmployee){
        statusEl.textContent='Load a valid employee ID above before checking this request.';statusEl.classList.add('error');return;
      }
      if(Object.values(payload).some(value=>!String(value||'').trim())){
        statusEl.textContent='Select a leave type and both dates to continue.';statusEl.classList.add('error');return;
      }
      if(payload.end<payload.start){statusEl.textContent='The last day cannot be earlier than the first day.';statusEl.classList.add('error');return;}
      const requestSequence=++reviewSequence;
      clearReview();
      currentPayload=payload;
      document.querySelector('#employee-context').value=payload.employee_id;
      sessionStorage.setItem('project16EmployeeId',payload.employee_id);
      document.querySelector('#employee-context-status').textContent=`Using ${matchedEmployee.name} · ${matchedEmployee.location}`;
      statusEl.textContent='Checking the sample balance and holiday calendar…';
      try{
        const {data}=await postJson('/api/advice',payload);
        if(requestSequence!==reviewSequence)return;
        currentPayload=payload;
        renderAdvice(data);
        adviceEl.classList.remove('hidden');
        confirmation.classList.remove('hidden');
        setStep(2);
        statusEl.textContent='Review the estimate and policy limitations below.';
        adviceEl.scrollIntoView({behavior:'smooth',block:'nearest'});
      }catch(error){if(requestSequence!==reviewSequence)return;statusEl.textContent=error.message;statusEl.classList.add('error');}
    });
    function renderAdvice(data){
      const shortfall=data.shortfall_days>0;
      const holidays=data.calculation.excluded_holidays;
      const holidayHtml=holidays.length
        ?`<div class="holiday-list" aria-label="Excluded listed holidays">${holidays.map(holiday=>`<span class="holiday-chip">${esc(holiday.name)} · ${esc(holiday.date)}</span>`).join('')}</div>`
        :'<div class="notice info">No listed holiday falls on a demo working day in these dates.</div>';
      adviceEl.innerHTML=`
        <div class="result-head"><div><h3>Advice ready for review</h3><p class="result-sub">${esc(data.employee.name)} · ${esc(data.employee.employee_id)} · ${esc(data.employee.location)} · ${esc(data.leave_type)}</p></div><span class="pill ${shortfall?'warn':''}"><span aria-hidden="true">${shortfall?'!':'✓'}</span>${shortfall?'Balance shortfall':'Within listed balance'}</span></div>
        <div class="stats"><div class="stat"><span class="stat-value">${data.requested_working_days}</span><span class="stat-label">Days requested</span></div><div class="stat"><span class="stat-value">${data.available_balance_days}</span><span class="stat-label">Dataset balance</span></div><div class="stat"><span class="stat-value">${data.projected_balance_after_approval}</span><span class="stat-label">Projected after approval</span></div></div>
        <div class="notice ${shortfall?'warn':'info'}"><b>${esc(data.advice)}</b>${shortfall?' You may still submit for human review; no outcome is implied.':''}</div>
        <div class="notice warn"><b>Policy eligibility: undetermined.</b> ${esc(data.policy_eligibility_message)}</div>
        <div class="notice info">${esc(data.calculation.calendar_assumption)}</div>
        ${holidayHtml}
        <div class="policy-citation">Policy source: no approved policy or section was supplied. Balance and holiday data sources: ${esc(data.evidence.map(item=>item.source).join(', '))}. A balance comparison is not eligibility or approval.</div>
        <ul class="result-list"><li>Source records are synthetic and are not verified employee or official calendar data.</li><li>${shortfall?'The projected balance is below zero by '+esc(data.shortfall_days)+' day(s). No alternative is suggested because the supplied policy does not define alternatives.':'No policy eligibility result is inferred from this comparison.'}</li></ul>`;
      document.querySelector('#request-summary').innerHTML=`<b>Request summary</b><br>${esc(data.employee.name)} · ${esc(data.employee.employee_id)} · ${esc(data.employee.location)}<br>${esc(data.leave_type)} · ${esc(currentPayload.start)} to ${esc(currentPayload.end)} · ${esc(data.requested_working_days)} working day(s)<br>Projected balance after approval: ${esc(data.projected_balance_after_approval)} days (estimate only; no balance deduction occurs now).`;
    }
    confirmBox.addEventListener('change',()=>{submitButton.disabled=!confirmBox.checked||submitting;setStep(confirmBox.checked?3:2);});
    document.querySelector('#edit-request').addEventListener('click',()=>{
      clearReview('Update the details, then run the check again.');
      document.querySelector('#start').focus();
    });
    submitButton.addEventListener('click',async()=>{
      if(!confirmBox.checked||!currentPayload||submitting)return;
      submitting=true;submitButton.disabled=true;submitResult.textContent='Saving your confirmed request…';
      try{
        const {response,data}=await postJson('/api/submit',{...currentPayload,confirmation:true});
        if(response.status===409){submitResult.innerHTML=`<div class="notice warn"><b>Duplicate prevented.</b> ${esc(data.message)}</div>`;return;}
        submitResult.innerHTML=`<div class="notice info"><b>Request saved · ${esc(data.request_id)}</b><br>Status: ${esc(data.status)}. This is not an approval; the balance was not deducted.</div>`;
        confirmBox.checked=false;setStep(3);
      }catch(error){submitResult.innerHTML=`<div class="notice error">${esc(error.message)}</div>`;submitButton.disabled=false;}
      finally{submitting=false;}
    });
    let activeTab='request';
    const tabNames={overview:'Overview',request:'New request',balances:'My balances',requests:'My requests',calendar:'My leave calendar',policy:'Policy guide',contact:'Contact HR'};
    const employeeContext=document.querySelector('#employee-context');
    const contextStatus=document.querySelector('#employee-context-status');
    employeeContext.value=sessionStorage.getItem('project16EmployeeId')||'';
    if(employeeContext.value)document.querySelector('#employee').value=employeeContext.value;
    employeeContext.addEventListener('input',()=>{
      if(currentPayload&&employeeContext.value.trim().toLowerCase()!==currentPayload.employee_id.toLowerCase()){
        reviewSequence++;
        clearReview('Employee ID changed. Run the check again before submitting.');
      }
    });
    function showTab(tab){
      if(!tabNames[tab])return;
      activeTab=tab;
      document.querySelectorAll('.tab-view').forEach(view=>view.classList.toggle('hidden',view.id!==(tab==='request'?'request-view':`${tab}-view`)));
      document.querySelectorAll('.nav-item[data-tab]').forEach(button=>{
        const active=button.dataset.tab===tab;
        button.classList.toggle('active',active);
        if(active)button.setAttribute('aria-current','page');else button.removeAttribute('aria-current');
      });
      document.title=`${tabNames[tab]} | People Desk`;
      if(tab==='overview')loadOverview();
      if(tab==='balances')loadBalances();
      if(tab==='requests')loadRequests();
      if(tab==='calendar')loadCalendar();
      if(tab==='policy')loadPolicy();
      if(tab==='contact')loadContact();
      window.scrollTo({top:0,behavior:'smooth'});
    }
    document.querySelectorAll('.nav-item[data-tab]').forEach(button=>button.addEventListener('click',()=>showTab(button.dataset.tab)));
    function currentEmployeeId(){return employeeContext.value.trim();}
    function escapeError(error){return esc(error?.message||String(error));}
    async function getJson(url){
      const response=await fetch(url,{headers:{'Accept':'application/json'}});
      let data;try{data=await response.json()}catch{throw new Error('The service returned an unreadable response.')}
      if(!response.ok){const detail=typeof data.error==='string'?data.error:(data.error?.message||data.message||'No matching demo record was found.');throw new Error(detail)}
      return data;
    }
    function employeeGate(){
      const id=currentEmployeeId();
      if(id)return null;
      return '<div class="data-card"><div class="empty-state"><b>Load a demo employee first</b>Enter an employee ID in the bar above and choose Load to see that employee’s sample records.</div></div>';
    }
    function failedState(error){return `<div class="data-card"><div class="empty-state"><b>Could not load this view</b>${escapeError(error)}</div></div>`;}
    function renderTable(headers,rows){
      if(!rows.length)return '<div class="empty-state"><b>No matching records</b>There are no rows to show for this selection.</div>';
      return `<div class="table-wrap"><table class="data-table"><thead><tr>${headers.map(header=>`<th>${esc(header.label)}</th>`).join('')}</tr></thead><tbody>${rows.map(row=>`<tr>${headers.map(header=>`<td>${header.render?header.render(row[header.key]):esc(row[header.key]??'')}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
    }
    const requestHeaders=[
      {key:'request_id',label:'Request ID'},
      {key:'leave_type',label:'Leave type'},
      {key:'start',label:'From'},
      {key:'end',label:'To'},
      {key:'days',label:'Days'},
      {key:'status',label:'Status',render:value=>`<span class="status-pill">${esc(value)}</span>`}
    ];
    async function loadOverview(){
      const target=document.querySelector('#overview-content');
      const gate=employeeGate();if(gate){target.innerHTML=gate;return;}
      target.innerHTML='<div class="data-card wide"><div class="empty-state">Loading your demo overview…</div></div>';
      try{
        const data=await getJson(`/api/overview?employee_id=${encodeURIComponent(currentEmployeeId())}`);
        const recent=data.recent_requests||[];
        target.innerHTML=`<div class="data-card wide"><h2>Welcome, ${esc(data.employee.name)}</h2><p>${esc(data.employee.employee_id)} · ${esc(data.employee.location)} · synthetic demo records</p><div class="metric-row"><div class="metric"><strong>${data.balance_count}</strong><span>Balance categories</span></div><div class="metric"><strong>${data.request_count}</strong><span>Recorded requests</span></div><div class="metric"><strong>${data.pending_request_count}</strong><span>Pending in demo file</span></div></div></div><div class="data-card wide"><h2>Recent requests</h2><p>Latest rows for this demo employee, as stored in the supplied CSV.</p>${renderTable(requestHeaders,recent)}</div>`;
      }catch(error){target.innerHTML=failedState(error)}
    }
    async function loadBalances(){
      const target=document.querySelector('#balances-content');
      const gate=employeeGate();if(gate){target.innerHTML=gate;return;}
      target.innerHTML='<div class="data-card"><div class="empty-state">Loading supplied balance rows…</div></div>';
      try{
        const data=await getJson(`/api/balances?employee_id=${encodeURIComponent(currentEmployeeId())}`);
        target.innerHTML=`<div class="data-card"><h2>${esc(data.employee.name)} <span style="font-weight:400;color:#75857c">· ${esc(data.employee.location)}</span></h2><p>Listed demo balances from ${esc(data.source)}. These values are not verified entitlements.</p><div class="balance-grid">${data.balances.map(item=>`<div class="balance-card"><span>${esc(item.leave_type)}</span><strong>${esc(item.balance_days)}</strong><small>sample balance · days</small></div>`).join('')}</div><p class="note">All categories in this dataset are for demonstration and testing; supported organizational categories are unconfirmed.</p></div>`;
      }catch(error){target.innerHTML=failedState(error)}
    }
    async function loadRequests(){
      const target=document.querySelector('#requests-content');
      const gate=employeeGate();if(gate){target.innerHTML=gate;return;}
      target.innerHTML='<div class="data-card"><div class="empty-state">Loading request history…</div></div>';
      try{
        const data=await getJson(`/api/requests?employee_id=${encodeURIComponent(currentEmployeeId())}`);
        target.innerHTML=`<div class="data-card"><h2>${esc(data.count)} recorded request${data.count===1?'':'s'}</h2><p>Rows for ${esc(data.employee.employee_id)} from ${esc(data.source)}. Status is shown as stored; no approval action is available here.</p>${renderTable(requestHeaders,data.requests)}</div>`;
      }catch(error){target.innerHTML=failedState(error)}
    }
    async function loadCalendar(){
      const target=document.querySelector('#calendar-content');
      const month=document.querySelector('#calendar-month').value;
      if(!month){target.innerHTML='<div class="data-card"><div class="empty-state">Choose a month to view your calendar.</div></div>';return;}
      if(!matchedEmployee){target.innerHTML='<div class="data-card"><div class="empty-state"><b>Load an employee first</b>The calendar uses only requests and holidays matching the loaded employee and location.</div></div>';return;}
      target.innerHTML='<div class="data-card"><div class="empty-state">Loading your calendar from supplied records…</div></div>';
      try{
        const data=await getJson(`/api/employee-calendar?employee_id=${encodeURIComponent(matchedEmployee.employee_id)}&month=${encodeURIComponent(month)}`);
        const [year,mon]=month.split('-').map(Number), first=new Date(year,mon-1,1), monthDays=new Date(year,mon,0).getDate();
        const offset=(first.getDay()+6)%7, count=Math.ceil((offset+monthDays)/7)*7;
        const byDate=new Map(),holidayByDate=new Map();
        for(const event of data.requests){const s=new Date(`${event.start}T12:00:00`),e=new Date(`${event.end}T12:00:00`);for(let day=new Date(s);day<=e;day.setDate(day.getDate()+1)){const iso=isoDate(day);if(iso.startsWith(month)){if(!byDate.has(iso))byDate.set(iso,[]);byDate.get(iso).push(event)}}}
        for(const holiday of data.holidays)holidayByDate.set(holiday.date,holiday);
        const preview={start:document.querySelector('#start').value,end:document.querySelector('#end').value,type:document.querySelector('#leave-type').value};
        const headers=['Mon','Tue','Wed','Thu','Fri','Sat','Sun'].map(day=>`<div class="weekday">${day}</div>`).join('');
        let cells='';
        for(let index=0;index<count;index++){
          const day=new Date(year,mon-1,1-offset+index),iso=isoDate(day),inMonth=day.getMonth()===mon-1,weekend=data.weekend_days.includes((day.getDay()+6)%7),today=iso===isoDate(new Date());
          const entries=[];
          const holiday=holidayByDate.get(iso);if(holiday)entries.push(`<button type="button" class="day-entry holiday" data-detail="${esc(iso)}|holiday|${esc(holiday.name)}|Public holiday">✦ ${esc(holiday.name)} · Holiday</button>`);
          for(const event of byDate.get(iso)||[]){const status=event.status.toLowerCase(),kind=status==='approved'?'approved':status==='pending approval'?'pending':'inactive';entries.push(`<button type="button" class="day-entry ${kind}" data-detail="${esc(iso)}|request|${esc(event.leave_type)}|${esc(event.status)}">${esc(event.leave_type)} · ${esc(event.status)}</button>`)}
          if(inMonth&&preview.start&&preview.end&&preview.end>=preview.start&&iso>=preview.start&&iso<=preview.end){entries.push(`<button type="button" class="day-entry preview" data-detail="${esc(iso)}|preview|${esc(preview.type||'Leave request')}|Unsaved preview">◇ ${esc(preview.type||'Selected leave')} · Unsaved preview</button>`)}
          cells+=`<div class="day-cell ${weekend?'weekend':''} ${inMonth?'':'outside'} ${today?'today':''}" data-date="${iso}"><div class="day-number"><span>${day.getDate()}</span></div>${entries.join('')}</div>`;
        }
        target.innerHTML=`<div class="data-card"><h2>${esc(data.employee.name)} · ${esc(data.employee.location)}</h2><p>${esc(data.employee.employee_id)} · ${data.requests.length} supplied request(s) overlap this month. Weekends use the illustrative demo workweek and do not imply availability.</p><div class="calendar-scroll"><div class="month-grid" role="grid" aria-label="${esc(month)} calendar">${headers}${cells}</div></div><div id="calendar-detail" class="calendar-detail" aria-live="polite">Select or focus a calendar entry to see its date, type, and status.</div>${data.requests.length===0?'<div class="empty-state calendar-empty"><b>No requests in the supplied records for this employee and month</b>This is an empty record view only; it does not indicate approval or availability.</div>':''}<p class="note">${esc(data.calendar_assumption)} Public holidays and request rows come from ${esc(data.source.join(' and '))}. All records are synthetic.</p></div>`;
        target.querySelectorAll('.day-entry').forEach(button=>{const reveal=()=>{const [d,kind,type,status]=button.dataset.detail.split('|');document.querySelector('#calendar-detail').innerHTML=`<b>${kind==='holiday'?'Public holiday':kind==='preview'?'Unsaved selected dates':'Leave entry'}</b> · ${esc(d)} · ${esc(type)} · ${esc(status)}`};button.addEventListener('click',reveal);button.addEventListener('focus',reveal)});
      }catch(error){target.innerHTML=failedState(error)}
    }
    function isoDate(value){return `${value.getFullYear()}-${String(value.getMonth()+1).padStart(2,'0')}-${String(value.getDate()).padStart(2,'0')}`;}
    async function loadPolicy(){
      const target=document.querySelector('#policy-content');
      target.innerHTML='<div class="data-card"><div class="empty-state">Checking configured policy sources…</div></div>';
      try{
        const data=await getJson('/api/policy');
        target.innerHTML=`<div class="data-card wide"><div class="policy-card"><div class="policy-head"><strong>Approved policy source</strong><span class="policy-tag">${data.approved_policy_available?'Connected':'Not available'}</span></div><p class="policy-copy">${esc(data.message)}</p></div><h2 style="margin-top:17px">Information still needed</h2><p>These topics remain unconfirmed. The advisor will not infer their values.</p><div class="policy-topic-list">${data.topics_to_confirm.map(topic=>`<div class="policy-topic">${esc(topic)}</div>`).join('')}</div></div>`;
      }catch(error){target.innerHTML=failedState(error)}
    }
    async function loadContact(){
      const target=document.querySelector('#contact-content');
      target.innerHTML='<div class="data-card"><div class="empty-state">Checking support details…</div></div>';
      try{
        const data=await getJson('/api/hr-contact');
        target.innerHTML=`<div class="data-card contact-panel"><div class="contact-icon" aria-hidden="true">?</div><h2>HR contact is not configured</h2><p>${esc(data.message)}</p><div class="notice warn">No email, phone number, approver, or escalation route has been provided. Contact details must come from the project owner or an approved HR source.</div><button type="button" class="secondary" id="open-policy-tab" style="margin-top:13px">View missing policy details</button></div>`;
        document.querySelector('#open-policy-tab').addEventListener('click',()=>showTab('policy'));
      }catch(error){target.innerHTML=failedState(error)}
    }
    document.querySelector('#employee-context-form').addEventListener('submit',async event=>{
      event.preventDefault();
      const id=currentEmployeeId();
      if(!id){contextStatus.textContent='Enter an employee ID first.';return;}
      matchedEmployee=null;
      document.querySelector('#employee-match').textContent='Looking up the employee in the supplied balance records…';
      contextStatus.textContent='Looking up synthetic employee…';
      clearReview('Employee changed. Check the request again after the lookup completes.');
      try{
        const response=await fetch(`/api/employee?employee_id=${encodeURIComponent(id)}`);
        const data=await response.json();
        if(!response.ok||!data.ok)throw new Error(data.message||'Employee ID was not found in the demo records.');
        matchedEmployee=data;
        sessionStorage.setItem('project16EmployeeId',data.employee_id);
        employeeContext.value=data.employee_id;
        document.querySelector('#employee-match').innerHTML=`Matched employee: <b>${esc(data.name)}</b> · ${esc(data.location)} <span class="field-hint">(${esc(data.employee_id)})</span>`;
        contextStatus.textContent=`Loaded ${data.name} · ${data.location} (demo)`;
        if(activeTab==='overview')loadOverview();
        if(activeTab==='balances')loadBalances();
        if(activeTab==='requests')loadRequests();
        if(activeTab==='calendar')loadCalendar();
      }catch(error){document.querySelector('#employee-match').textContent=error.message;contextStatus.textContent=error.message;}
    });
    const now=new Date();
    document.querySelector('#calendar-month').value=`${now.getFullYear()}-${String(now.getMonth()+1).padStart(2,'0')}`;
    document.querySelector('#calendar-month').addEventListener('change',loadCalendar);
    document.querySelector('#calendar-prev').addEventListener('click',()=>shiftMonth(-1));
    document.querySelector('#calendar-next').addEventListener('click',()=>shiftMonth(1));
    function shiftMonth(amount){const el=document.querySelector('#calendar-month');if(!el.value)return;const [y,m]=el.value.split('-').map(Number);const d=new Date(y,m-1+amount,1);el.value=`${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}`;loadCalendar();}
    const initialId=sessionStorage.getItem('project16EmployeeId');
    employeeContext.addEventListener('input',()=>{
      if(matchedEmployee&&employeeContext.value.trim().toLowerCase()!==matchedEmployee.employee_id.toLowerCase()){
        matchedEmployee=null;document.querySelector('#employee-match').textContent='Load this ID to confirm it matches the supplied records.';clearReview('Employee ID changed. Load the employee again before checking.');
        if(activeTab==='calendar')loadCalendar();
      }
    });
    if(initialId){employeeContext.value=initialId;document.querySelector('#employee-context-form').requestSubmit();}
    fields.forEach(field=>field.addEventListener('change',()=>{if(activeTab==='calendar')loadCalendar()}));
  