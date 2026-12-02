/* Pure browser inference; exported baseline logits include fitted preprocessing. */
(function (root) {
  'use strict';
  function rank(manifest, history, filters) {
    if (history.length && Array.isArray(history[0])) history = history.map(values => Object.fromEntries(manifest.columns.map((key,i)=>[key,values[i]])));
    const date = new Date(`${filters.date}T00:00:00Z`);
    if (!/^\d{4}-\d{2}-\d{2}$/.test(filters.date) || Number.isNaN(date.getTime()) || date.toISOString().slice(0,10) !== filters.date || date.getUTCFullYear()<2000 || date.getUTCFullYear()>2100) throw new Error('Choose a valid travel date between 2000 and 2100.');
    if (filters.origin === filters.destination) throw new Error('Choose different origin and destination airports.');
    const month = date.getUTCMonth()+1, weekday = date.getUTCDay() || 7;
    if (!manifest.months.map(Number).includes(month)) throw new Error('Insufficient seasonal data for this month. Choose another month.');
    const sortKey = filters.sort === "cancellation_rate" ? "cancellation_rate" : "delay_probability";
    const offset = manifest.month_offsets[month] + manifest.weekday_offsets[weekday];
    return history.filter(r => r.Origin === filters.origin && r.Dest === filters.destination && (filters.window === 'Any time' || r.DepTimeBlk === filters.window) && r.completed_samples >= manifest.metadata.min_samples).map(r => {
      const z=r.logit+offset;
      const probability = z >= 0 ? 1/(1+Math.exp(-z)) : Math.exp(z)/(1+Math.exp(z));
      const {logit, ...row} = r;
      return {...row, delay_probability:probability, airline_name:manifest.airlines[r.Reporting_Airline]?.name || r.Reporting_Airline, departure_label:manifest.windows.find(w=>w.value===r.DepTimeBlk)?.label || r.DepTimeBlk};
    }).sort((a,b) => a[sortKey]-b[sortKey] || (sortKey === "cancellation_rate" ? a.delay_probability-b.delay_probability : 0) || (a.Reporting_Airline < b.Reporting_Airline ? -1 : a.Reporting_Airline > b.Reporting_Airline ? 1 : 0) || (a.DepTimeBlk < b.DepTimeBlk ? -1 : a.DepTimeBlk > b.DepTimeBlk ? 1 : 0)).slice(0,10);
  }
  const escape = value => String(value).replace(/[&<>"']/g, c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const percent = n => `${(n*100).toFixed(1)}%`;
  const count = n => Number(n).toLocaleString('en-US');
  function render(manifest, rows) {
    const headings=['Rank','Airline','Departure window','Delay chance','Historical delay cause','Cancellation rate','Completed samples'];
    const classes=['rank-cell','airline-cell','window-cell','probability-cell','cause-cell','',''];
    return '<table class="flight-results" aria-label="Top ten historical flight options"><thead><tr>'+headings.map(h=>`<th scope="col">${h}</th>`).join('')+'</tr></thead><tbody>'+rows.map((r,i)=>{
      const airline=manifest.airlines[r.Reporting_Airline];
      const name=airline ? `<a href="${escape(airline.website)}" target="_blank" rel="noopener noreferrer" title="${escape(airline.note || 'Search availability on the official airline website')}">${escape(r.airline_name)}</a>` : escape(r.airline_name);
      const codes = Array.isArray(r.flight_codes) ? r.flight_codes : [];
      const codesHtml = codes.length ? `<small class="flight-codes">Historical codes: ${codes.slice(0,3).map(escape).join(', ')}</small>` + (codes.length>3 ? `<details class="flight-code-details"><summary>Show all ${codes.length} codes</summary><small>${codes.map(escape).join(', ')}</small></details>` : '') : '<small class="flight-codes">Flight codes unavailable</small>';
      let cause=escape(r.historical_cause || 'Insufficient cause data');
      if (r.cause_share !== null && Number.isFinite(r.cause_share)) cause+=`<small>${(r.cause_share*100).toFixed(0)}% of reported delay minutes</small>`;
      cause+=`<small>${count(r.cause_samples || 0)} flights with cause reports</small>`;
      const cells=[i+1,`<span class="mobile-rank">#${i+1}</span>${name}${codesHtml}`,escape(r.departure_label),percent(r.delay_probability),cause,percent(r.cancellation_rate),`${count(r.completed_samples)}<small>${count(r.historical_flights)} total historical flights</small>`];
      return `<tr class="result-row rank-${i<3?i+1:'standard'}">`+cells.map((v,j)=>`<td class="${classes[j]}" data-label="${headings[j]}">${v}</td>`).join('')+'</tr>';
    }).join('')+'</tbody></table>';
  }
  function csv(rows) {
    if (!rows.length) return '';
    const exported=rows.map(r=>{const {Reporting_Airline, DepTimeBlk, Distance, airline_name, departure_label,...rest}=r; return {...rest,Airline:airline_name,'Departure window':departure_label};});
    const keys=Object.keys(exported[0]);
    const quote=v=>v==null?'':`"${String(v).replace(/"/g,'""')}"`;
    return keys.map(quote).join(',')+'\n'+exported.map(r=>keys.map(k=>quote(r[k])).join(',')).join('\n')+'\n';
  }
  const api={rank,render,csv};
  if(typeof module!=='undefined' && module.exports) module.exports=api;
  else root.FlightScoring=api;
})(typeof globalThis!=='undefined'?globalThis:this);
