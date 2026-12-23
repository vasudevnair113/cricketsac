'use strict';
let config, latest, activeRequest, timer, generation=0;
const $=id=>document.getElementById(id);
const defaults={batsman:'virat kohli',bowler:'sunil narine',batsmanHand:'right',bowlerType:'off spin',ground:'eden gardens, kolkata',format:'t20 domestic',length:'length ball',line:'outside off',variation:'stock'};
const fields=[['batsman','Batter'],['bowler','Bowler'],['batsmanHand','Batting Hand'],['bowlerType','Bowler Style'],['ground','Ground'],['format','Competition Format'],['length','Planned Length'],['line','Planned Line'],['variation','Planned Variation']];
const settings=[['boundary','Boundary Scale (CSV Units)',80,220,150,1],['inner_fraction','Inner Radius / Boundary Radius',.3,.8,.4,.01],['max_outside','Maximum Outside Inner Circle',0,9,5,1],['reach','Coverage Reach (CSV Units)',5,40,18,1],['wicket_weight','Catch-Opportunity Objective Weight',0,10,0,.5],['catch_assumption','Assumed Catch Conversion',0,1,.15,.05]];
const descriptions={
 'Expected runs / recorded shot':'Predicted average batter runs for shots with recorded, valid coordinates and outcomes',
 'Predicted wicket probability':'Model-estimated chance of a wicket on a delivery in the selected context',
 'Training matchup deliveries':'Number of deliveries between this batter and bowler in the model’s training data',
 'Run coverage proxy':'Estimates how well fielders cover predicted scoring shots, assuming at most two preventable runs per shot and excluding sixes',
 'Catch-opportunity proxy':'Scores coverage of predicted aerial shots, excluding sixes, using the assumed catch conversion rate',
 'Highlighted Shot Type':'Shot type with the highest predicted probability in the forecast',
 'Predicted Probability':'Predicted chance of the highlighted shot type'};
const title=s=>s.replace(/(^|[\s/(-])\w/g,c=>c.toUpperCase());
// Explicit same-venue aliases only; city-qualified County Grounds remain distinct.
const groundAliases={
 'rajiv gandhi international stadium, hyderabad':'rajiv gandhi international cricket stadium, hyderabad',
 'the rose bowl':'the rose bowl, southampton'
};
function uniqueGrounds(options){
 return [...new Set(options.map(name=>options.includes(groundAliases[name])?groundAliases[name]:name))].sort();
}
function select(key,label,options,parent,value){if(key==='ground'){options=uniqueGrounds(options);value=groundAliases[value]||value;}const wrap=document.createElement('label');wrap.textContent=label;const el=document.createElement('select');el.id=key;el.name=key;for(const item of options){const o=document.createElement('option');o.value=item;o.textContent=title(String(item));el.append(o)}if(options.includes(value))el.value=value;wrap.append(el);$(parent).append(wrap)}
function slider(key,label,min,max,value,step,parent){const wrap=document.createElement('label'),row=document.createElement('span'),caption=document.createElement('span'),output=document.createElement('output'),input=document.createElement('input');row.className='range-label';caption.textContent=label;output.id=key+'-value';output.htmlFor=key;input.type='range';input.id=key;input.name=key;Object.assign(input,{min,max,step,value});output.value=input.value;input.addEventListener('input',()=>output.value=input.value);row.append(caption,output);wrap.append(row,input);$(parent).append(wrap)}
function traits(){for(const [field,player] of [['batsmanHand','batsman'],['bowlerType','bowler']]){const rec=config.traits[field]?.[$(player).value];for(const option of $(field).options)option.textContent=title(option.value)+(option.value===rec?' (Recommended)':'')}}
function payload(){return {context:Object.fromEntries([...fields.map(([key])=>[key,$(key).value]),['over',+$('over').value],['inns',+$('inns').value]]),settings:Object.fromEntries(settings.map(([key])=>[key,+$(key).value]))}}
function positionTooltip(help,tip){tip.style.display='block';const anchor=help.getBoundingClientRect(),width=tip.getBoundingClientRect().width,height=tip.offsetHeight,left=Math.max(16,Math.min(anchor.left,window.innerWidth-width-16)),above=anchor.top-height-8,top=above>=8?above:Math.min(window.innerHeight-height-8,anchor.bottom+8);tip.style.left=`${left}px`;tip.style.top=`${Math.max(8,top)}px`;tip.style.display=''}
const metricHeadingLines={
 'Expected runs / recorded shot':['Expected Runs /','Recorded Shot'],
 'Predicted wicket probability':['Predicted Wicket','Probability'],
 'Training matchup deliveries':['Training Matchup','Deliveries'],
 'Run coverage proxy':['Run Coverage','Proxy'],
 'Catch-opportunity proxy':['Catch-Opportunity','Proxy'],
 'Highlighted Shot Type':['Highlighted Shot','Type'],
 'Predicted Probability':['Predicted','Probability']
};
function metric(parent,label,value){const card=document.createElement('div'),name=document.createElement('div'),help=document.createElement('span'),tip=document.createElement('span'),number=document.createElement('div'),tail=document.createElement('span');const [first,second]=metricHeadingLines[label];name.className='metric-label';const firstLine=document.createElement('span');firstLine.className='metric-label-line';firstLine.textContent=first;name.append(firstLine);tail.className='metric-label-tail';tail.textContent=second;help.className='help';help.setAttribute('aria-label',descriptions[label]);help.textContent='i';tip.className='tooltip';tip.setAttribute('role','tooltip');tip.textContent=descriptions[label];help.append(tip);help.addEventListener('mouseenter',()=>positionTooltip(help,tip));tail.append(help);name.append(tail);number.className='metric-value';number.textContent=value;card.append(name,number);$(parent).append(card)}
const xy=(angle,r)=>[-r*Math.cos(angle*Math.PI/180),-r*Math.sin(angle*Math.PI/180)];
const plotOptions={responsive:true,displayModeBar:false,displaylogo:false,scrollZoom:false,doubleClick:false};
const fieldOptions={...plotOptions,scrollZoom:true};
// Plotly uses pixel sizes, so keep its labels and markers in step with CSS rems.
const plotSize=value=>value*parseFloat(getComputedStyle(document.documentElement).fontSize)/16;
let chartResizeTimer;
window.addEventListener('resize',()=>{
 clearTimeout(chartResizeTimer);
 chartResizeTimer=setTimeout(()=>{
  const field=$('field'),shots=$('shots');
  if(field.data){
   const indices=field.data.map((trace,index)=>trace.mode==='markers+text'?index:-1).filter(index=>index>=0);
   Plotly.restyle(field,{'textfont.size':plotSize(11),'marker.size':indices.map(index=>plotSize(field.data[index].text[0]==='Batter'?9:11))},indices);
  }
  if(shots.data)Plotly.relayout(shots,{'font.size':plotSize(11),'hoverlabel.font.size':plotSize(12),'margin.l':plotSize(10),'margin.r':plotSize(15),'margin.t':plotSize(10),'margin.b':plotSize(18)});
 },100);
});
function fieldPlot(result,request){const radius=request.settings.boundary,inner=request.settings.inner_fraction,overlay=config.overlays[request.context.ground],traces=[],images=[];let xr=[-radius*1.15,radius*1.15],yr=[-radius*1.15,radius*1.15],scale,pitchLength=radius*.22;
 if(overlay){scale=radius/(overlay.radii.reduce((a,b)=>a+b,0)/360);let left=-overlay.batter[0]*scale,top=overlay.batter[1]*scale,w=overlay.width*scale,h=overlay.height*scale;images.push({source:overlay.image,xref:'x',yref:'y',x:left,y:top,sizex:w,sizey:h,xanchor:'left',yanchor:'top',sizing:'stretch',layer:'below'});xr=[Math.min(xr[0],left),Math.max(xr[1],left+w)];yr=[Math.min(yr[0],top-h),Math.max(yr[1],top)];pitchLength=(overlay.batter[1]-overlay.far_wicket[1])*scale;
 const outline=Array.from({length:361},(_,i)=>xy(i,result.boundary_profile[i%360]));traces.push({x:outline.map(p=>p[0]),y:outline.map(p=>p[1]),mode:'lines',line:{color:'#eef2e9',width:1},hoverinfo:'skip',showlegend:false});
 const edges=[0,...config.radial_edges,Math.max(...config.radial_centers)].map(v=>v/Math.max(...config.radial_centers)),maxP=Math.max(...result.spatial_probability);
 for(let sector=0;sector<12;sector++)for(let band=0;band<3;band++){const points=[];for(let a=sector*30;a<=(sector+1)*30;a++)points.push(xy(a,result.boundary_profile[a%360]*edges[band+1]));for(let a=(sector+1)*30;a>=sector*30;a--)points.push(xy(a,result.boundary_profile[a%360]*edges[band]));points.push(points[0]);const p=result.spatial_probability[sector*3+band],t=p/maxP;traces.push({x:points.map(p=>p[0]),y:points.map(p=>p[1]),mode:'lines',line:{width:0},fill:'toself',fillcolor:`rgba(245,${Math.round(225-145*t)},${Math.round(100-55*t)},.4)`,text:`${(p*100).toFixed(1)}% of predicted shots`,hoverinfo:'text',hoveron:'fills',showlegend:false})}
 }else{images.push({source:'/assets/fallback_field.svg',xref:'x',yref:'y',x:-radius*1.1,y:radius*1.1,sizex:radius*2.2,sizey:radius*2.2,xanchor:'left',yanchor:'top',sizing:'stretch',layer:'below'});traces.push({x:result.endpoints.map(p=>p[0]),y:result.endpoints.map(p=>p[1]),mode:'markers',marker:{size:result.spatial_probability.map(p=>10+140*Math.sqrt(p)),color:result.spatial_probability,colorscale:'YlOrRd',opacity:.5},text:result.spatial_probability.map(p=>`${(p*100).toFixed(1)}% of predicted shots`),hoverinfo:'text',showlegend:false})}
 for(const r of overlay?[radius*inner]:[radius,radius*inner]){const points=Array.from({length:181},(_,i)=>xy(i*2,r));traces.push({x:points.map(p=>p[0]),y:points.map(p=>p[1]),mode:'lines',line:{color:'#e1e9de',dash:r===radius?'solid':'dash',width:1},hoverinfo:'skip',showlegend:false})}
 traces.push({x:[0,0],y:[0,pitchLength],mode:'lines',line:{color:'#b29766',width:9},hoverinfo:'skip',showlegend:false});
 traces.push({x:result.fielders.map(f=>f.x),y:result.fielders.map(f=>f.y),mode:'markers+text',text:result.fielders.map(f=>f.name),textposition:'top center',textfont:{color:'white',size:plotSize(11)},marker:{size:plotSize(11),color:'#d5534d',line:{color:'white',width:1}},hovertemplate:'%{text}<extra></extra>',showlegend:false});
 traces.push({x:[0],y:[0],mode:'markers+text',text:['Batter'],textposition:'bottom left',textfont:{color:'white',size:plotSize(11)},marker:{size:plotSize(9),color:'white',symbol:'diamond'},showlegend:false,hoverinfo:'skip'});
 Plotly.react('field',traces,{paper_bgcolor:'transparent',plot_bgcolor:'transparent',font:{family:'League Spartan, system-ui, sans-serif',color:'#f2e8e4'},margin:{l:0,r:0,t:0,b:0},xaxis:{range:xr,showgrid:false,zeroline:false,showticklabels:false},yaxis:{range:yr,scaleanchor:'x',showgrid:false,zeroline:false,showticklabels:false},images,dragmode:'pan'},fieldOptions).then(()=>bindFieldSectionHover($('field')));
 $('credit').replaceChildren();if(overlay){const source=document.createElement('a');source.href=overlay.source;source.target='_blank';source.rel='noopener noreferrer';source.textContent=overlay.ground;const license=document.createElement('a');license.href=overlay.license_url||overlay.source;license.target='_blank';license.rel='noopener noreferrer';license.textContent=overlay.license;$('credit').append('Ground image: ',source,` · ${overlay.author} · `,license)}
}
// Outline only the hovered probability region; keep Plotly's existing tooltip.
function bindFieldSectionHover(graph){
 if(graph._sectionHoverHandlers){
  graph.removeListener('plotly_hover',graph._sectionHoverHandlers.hover);
  graph.removeListener('plotly_unhover',graph._sectionHoverHandlers.clear);
  graph.removeListener('plotly_beforeplot',graph._sectionHoverHandlers.clear);
 }
 const clear=()=>graph.querySelectorAll('.section-hover').forEach(el=>el.classList.remove('section-hover'));
 const hover=event=>{
  clear();
  const point=event.points?.[0];
  if(!point)return;
  const trace=graph.data[point.curveNumber];
  if(!trace || trace.hoverinfo!=='text')return;
  const group=graph.querySelectorAll('.scatterlayer .trace')[point.curveNumber];
  if(trace.fill==='toself')group?.classList.add('section-hover');
  else if(Array.isArray(trace.text)&&trace.text[point.pointNumber]?.includes('of predicted shots'))
   group?.querySelectorAll('.point')[point.pointNumber]?.classList.add('section-hover');
 };
 clear();
 graph.on('plotly_hover',hover);
 graph.on('plotly_unhover',clear);
 graph.on('plotly_beforeplot',clear);
 graph._sectionHoverHandlers={hover,clear};
}
function shotChart(shots){
 const graph=$('shots');
 Plotly.react(graph,[{type:'bar',orientation:'h',x:shots.map(s=>s[1]),y:shots.map(s=>title(s[0])),marker:{color:shots.map((_,i)=>i?'rgba(255,255,255,.68)':'#ffffff')},hovertemplate:'%{x:.1%}<extra></extra>'}],{paper_bgcolor:'transparent',plot_bgcolor:'transparent',font:{family:'League Spartan, system-ui, sans-serif',color:'#ffffff',size:plotSize(11)},margin:{l:plotSize(10),r:plotSize(15),t:plotSize(10),b:plotSize(18)},xaxis:{tickformat:'.0%',rangemode:'tozero',gridcolor:'rgba(255,255,255,.22)',zeroline:false,fixedrange:true},yaxis:{autorange:'reversed',automargin:true,fixedrange:true},hovermode:'closest',hoverlabel:{bgcolor:'#181a18',bordercolor:'#ffffff',font:{family:'League Spartan, system-ui, sans-serif',color:'#ffffff',size:plotSize(12)}},dragmode:false,bargap:.3},plotOptions);
}
function render(result,request){latest=result;$('pooled').hidden=!result.pooled_inputs.length;$('pooled').textContent='Unknown or unseen inputs using pooled embeddings: '+result.pooled_inputs.join(', ');fieldPlot(result,request);
 $('primary-metrics').replaceChildren();metric('primary-metrics','Expected runs / recorded shot',result.expected_runs_per_recorded_shot.toFixed(2));metric('primary-metrics','Predicted wicket probability',(result.historical_wicket_probability*100).toFixed(1)+'%');metric('primary-metrics','Training matchup deliveries',result.training_matchup_deliveries.toLocaleString());
 $('proxy-metrics').replaceChildren();metric('proxy-metrics','Run coverage proxy',result.run_coverage_proxy.toFixed(3));metric('proxy-metrics','Catch-opportunity proxy',result.catch_opportunity_proxy.toFixed(3));
 const shots=Object.entries(result.shot_type_probabilities).sort((a,b)=>b[1]-a[1]).slice(0,12);$('highlighted-metrics').replaceChildren();metric('highlighted-metrics','Highlighted Shot Type',title(shots[0][0]));metric('highlighted-metrics','Predicted Probability',(shots[0][1]*100).toFixed(1)+'%');shotChart(shots);
 $('positions').replaceChildren();result.fielders.forEach((f,index)=>{const tr=document.createElement('tr');for(const value of [index===0?'Wicketkeeper':`Fielder ${index}`,f.name,f.outside?'Yes':'No']){const td=document.createElement('td');td.textContent=value;tr.append(td)}$('positions').append(tr)});
}
async function update(){const id=++generation;activeRequest?.abort();activeRequest=new AbortController();$('results').setAttribute('aria-busy','true');$('error').hidden=true;const request=payload();try{const response=await fetch('/api/predict',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(request),signal:activeRequest.signal});const result=await response.json();if(!response.ok)throw new Error(result.error||'Prediction failed.');if(id!==generation)return;render(result,request);$('results').setAttribute('aria-busy','false')}catch(error){if(error.name==='AbortError'||id!==generation)return;$('error').textContent='Could not update prediction: '+error.message;$('error').hidden=false;$('results').setAttribute('aria-busy','true')}}
async function init(){try{const response=await fetch('/config.json');if(!response.ok)throw new Error('Could not load model options.');config=await response.json();for(const [key,label] of fields)select(key,label,config.options[key],'matchup',defaults[key]);slider('over','Over (1-Based)',1,20,10,1,'match-context');select('inns','Innings',[1,2],'match-context',1);for(const args of settings)slider(...args,'settings');traits();$('controls').addEventListener('submit',e=>e.preventDefault());$('controls').addEventListener('input',()=>{traits();clearTimeout(timer);timer=setTimeout(update,150)});await update()}catch(error){$('error').hidden=false;$('error').textContent=error.message;}}
init();
