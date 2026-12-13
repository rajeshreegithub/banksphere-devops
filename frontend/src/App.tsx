import {useEffect,useState} from "react";
const API=import.meta.env.VITE_API_URL||"http://localhost:8000";
type Acc={id:string;number:string;type:string;balance:string};
type Tx={date:string;type:string;description:string;direction:string;amount:string};
export default function App(){
 const [tok,setTok]=useState(sessionStorage.getItem("t")||"");const [role,setRole]=useState("");
 const [accs,setAccs]=useState<Acc[]>([]);const [sel,setSel]=useState("");const [txs,setTxs]=useState<Tx[]>([]);
 const [msg,setMsg]=useState("");const [f,setF]=useState({email:"",password:"",full_name:"",amount:"",to:"",q:""});
 const call=async(p:string,o:RequestInit={},idem=false)=>{
  const h:Record<string,string>={"Content-Type":"application/json",...(tok?{Authorization:`Bearer ${tok}`}:{}),...(idem?{"Idempotency-Key":crypto.randomUUID()}:{})};
  const r=await fetch(API+p,{...o,headers:h});const j=r.status===204?{}:await r.json().catch(()=>({}));
  if(!r.ok)throw new Error(typeof j.detail==="string"?j.detail:"Request failed");return j;};
 const run=async(fn:()=>Promise<unknown>)=>{try{setMsg("");await fn();}catch(e){setMsg((e as Error).message);}};
 const load=()=>run(async()=>{const a=await call("/accounts");setAccs(a);if(!sel&&a[0])setSel(a[0].id);});
 const hist=()=>sel&&run(async()=>setTxs(await call(`/accounts/${sel}/transactions?q=${encodeURIComponent(f.q)}`)));
 useEffect(()=>{if(tok)load()},[tok]);useEffect(()=>{hist()},[sel,accs]);
 const login=()=>run(async()=>{const r=await call("/auth/login",{method:"POST",body:JSON.stringify({email:f.email,password:f.password})});
  sessionStorage.setItem("t",r.access_token);setRole(r.role);setTok(r.access_token);});
 const reg=()=>run(async()=>{await call("/auth/register",{method:"POST",body:JSON.stringify({email:f.email,password:f.password,full_name:f.full_name})});setMsg("Registered. Please log in.");});
 const money=(p:string)=>run(async()=>{await call(p,{method:"POST",body:JSON.stringify({account_id:sel,amount:f.amount,from_account_id:sel,to_account_number:f.to})},true);load();});
 const stmt=()=>run(async()=>{const r=await fetch(`${API}/accounts/${sel}/statement`,{headers:{Authorization:`Bearer ${tok}`}});
  const a=document.createElement("a");a.href=URL.createObjectURL(await r.blob());a.download="statement.csv";a.click();});
 const set=(k:string)=>(e:React.ChangeEvent<HTMLInputElement>)=>setF({...f,[k]:e.target.value});
 if(!tok)return <div className="wrap"><div className="card"><h2>BankSphere</h2>
  <input placeholder="Email" onChange={set("email")}/><input type="password" placeholder="Password (8+)" onChange={set("password")}/>
  <input placeholder="Full name (register)" onChange={set("full_name")}/><br/><button onClick={login}>Login</button><button onClick={reg}>Register</button><p className="err">{msg}</p></div></div>;
 return <><header><b>BankSphere {role==="admin"&&"(Admin)"}</b><button onClick={()=>{sessionStorage.clear();setTok("")}}>Logout</button></header>
 <div className="wrap"><p className="err">{msg}</p><button onClick={()=>run(async()=>{await call("/accounts?type=savings",{method:"POST"});load();})}>+ New account</button>
 <div className="grid">{accs.map(a=><div key={a.id} className="card" onClick={()=>setSel(a.id)} style={{outline:sel===a.id?"2px solid #0b3d91":"none"}}>
  <small>{a.type} · {a.number}</small><div className="bal">₹{a.balance}</div></div>)}</div>
 {sel&&<div className="card"><input placeholder="Amount" onChange={set("amount")}/><input placeholder="To account (BS…)" onChange={set("to")}/><br/>
  <button onClick={()=>money("/transactions/deposit")}>Deposit</button><button onClick={()=>money("/transactions/withdraw")}>Withdraw</button>
  <button onClick={()=>money("/transactions/transfer")}>Transfer</button><button onClick={stmt}>Statement CSV</button></div>}
 <div className="card"><input placeholder="Search" onChange={set("q")}/><button onClick={hist}>Search</button>
  {txs.map((t,i)=><div key={i}>{t.date.slice(0,10)} · {t.type} · {t.direction==="C"?"+":"-"}{t.amount} · {t.description}</div>)}</div></div></>;}
