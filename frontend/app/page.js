'use client';
import {useState} from 'react';
import SearchBox from '../components/SearchBox';
import ResultCard from '../components/ResultCard';
import Footer from '../components/Footer';
const API = process.env.NEXT_PUBLIC_API_URL || '/api';
export default function Home(){
 const [result,setResult]=useState(null),[matches,setMatches]=useState([]),[state,setState]=useState('');
 async function search(q){
  setState('loading');setResult(null);setMatches([]);
  try{
   const normalized=q.replace(/[٠-٩]/g,d=>'٠١٢٣٤٥٦٧٨٩'.indexOf(d));
   if(/^\d+$/.test(normalized)){ const r=await fetch(`${API}/results/${normalized}`); if(!r.ok) throw Error(); setResult(await r.json()); }
   else { const r=await fetch(`${API}/search?name=${encodeURIComponent(q)}`); const data=await r.json(); if(!r.ok||!data.length) throw Error(); if(data.length===1) return choose(data[0].seating_no); setMatches(data); }
   setState('');
  }catch{setState('notfound')}
 }
 async function choose(seat){setState('loading');setMatches([]);try{const r=await fetch(`${API}/results/${seat}`);if(!r.ok)throw Error();setResult(await r.json());setState('')}catch{setState('notfound')}}
 return <main><header><div className="brand"><span className="crest">ن</span><div><b>بوابة نتيجة الثانوية العامة</b><small>الدور الأول · ٢٠٢٦</small></div></div><a className="developer" href="https://www.instagram.com/nasser.gamal.official/" target="_blank" rel="noreferrer" aria-label="حساب المهندس ناصر جمال على إنستجرام"><span className="instagram-mark">◎</span><span><small>تطوير وتصميم</small><strong>المهندس ناصر جمال</strong></span></a></header>
 <section className="hero"><p className="eyebrow">استعلام سريع وآمن</p><h1>اعرف نتيجتك الآن</h1><p>ابحث برقم الجلوس أو بجزء من الاسم بالكامل</p><SearchBox onSearch={search} loading={state==='loading'}/></section>
 <section className="content">{state==='loading'&&<div className="loading"><i/> جارٍ البحث عن النتيجة…</div>}{state==='notfound'&&<div className="notice error">لم يتم العثور على نتيجة، تأكد من رقم الجلوس أو الاسم.</div>}
 {matches.length>0&&<div className="matches"><h2>اختر الطالب المطلوب</h2>{matches.map(x=><button key={x.seating_no} onClick={()=>choose(x.seating_no)}><span>{x.arabic_name}</span><b>{x.seating_no}</b></button>)}</div>}{result&&<ResultCard result={result}/>}</section><Footer/></main>
}
