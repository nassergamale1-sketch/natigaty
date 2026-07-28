'use client';
import {useState} from 'react';
export default function SearchBox({onSearch,loading}){const [q,setQ]=useState('');function submit(e){e.preventDefault();if(q.trim())onSearch(q.trim())}return <form className="search" onSubmit={submit}><span>⌕</span><input value={q} onChange={e=>setQ(e.target.value)} placeholder="اكتب رقم الجلوس أو الاسم" aria-label="البحث عن النتيجة"/><button disabled={loading}>{loading?'جارٍ البحث...':'بحث عن النتيجة'}</button></form>}
