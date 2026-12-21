(function(){
const box=document.getElementById('royal-token'), key='fernweh-verification';
if(!box){
 try{if(sessionStorage.getItem(key))document.getElementById('resume-post').hidden=false;}catch(e){}
 return;
}
let t=location.hash.slice(1);
if(t)history.replaceState(null,'',location.pathname);
try{
 if(t)sessionStorage.setItem(key,t.slice(0,100));
 else t=sessionStorage.getItem(key)||'';
 if(box.form)sessionStorage.removeItem(key);
}catch(e){}
box.value=t;
if(!/^[a-f0-9]{64}$/.test(t)){
 document.getElementById('seal').hidden=true;
 document.getElementById('broken').hidden=false;
}
})();
