const form=document.querySelector("#ask");
const history=document.querySelector("#conversation");
const statusText=document.querySelector("#status");
let context=null;
const add=(parent,tag,text)=>{
  const el=document.createElement(tag);
  el.textContent=text;
  parent.append(el);
  return el;
};
form.addEventListener("submit",async event=>{
  event.preventDefault();
  const question=form.elements.question.value.trim();
  if(!question || form.querySelector("button").disabled) return;
  const card=document.createElement("article");
  card.className="panel";
  add(card,"h2",question);
  history.prepend(card);
  form.querySelector("button").disabled=true;
  statusText.textContent="Checking the local database…";
  try {
    const res=await fetch("/ask",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({question,context})});
    const data=await res.json();
    if(!res.ok) throw new Error(data.error);
    add(card,"h3",data.title);
    add(card,"p",data.scope);
    const table=document.createElement("table");
    card.append(table);
    const header=table.createTHead().insertRow();
    for(const label of data.columns) add(header,"th",label).scope="col";
    const body=table.createTBody();
    for(const row of data.rows){
      const tr=body.insertRow();
      for(const value of row){
        const formatted=typeof value==="number"?value.toLocaleString("en-IN",{maximumFractionDigits:4}):value;
        add(tr,"td",formatted??"No data");
      }
    }
    const details=document.createElement("details");card.append(details);
    add(details,"summary","Query and bound values");
    add(details,"pre",data.sql+"\n"+JSON.stringify(data.params));
    context=data.context;
    statusText.textContent="Answer ready.";
    form.elements.question.value="";
  }catch(error){
    add(card,"p",error.message||"The local request failed.");
    statusText.textContent="Question could not be answered.";
  }finally{
    form.querySelector("button").disabled=false;
    form.elements.question.focus();
  }
});
