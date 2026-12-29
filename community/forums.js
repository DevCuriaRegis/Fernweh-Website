(()=>{
const area=document.querySelector('.forums textarea');
document.querySelectorAll('.forums [data-mark]').forEach(btn=>btn.addEventListener('click',()=>{
 const tag=btn.dataset.mark;
 const {selectionStart:a,selectionEnd:b}=area;
 const selection=area.value.slice(a,b);
 let before='['+tag+']',after='[/'+tag+']',text=selection;
 if(tag==='url'){
   const url=prompt('Enter an HTTPS address','https://');
   if(!url||!/^https:\/\/[^\s\[\]]+$/i.test(url))return;
   before='[url='+url+']';text=text||url;
 }else if(tag==='list'){
   before='[list][li]';after='[/li][/list]';text=text.split('\n').join('[/li][li]');
 }else if(tag.length===2&&tag!=='li'){
   before='';after='';text=tag;
 }
 area.setRangeText(before+text+after,a,b,'end');
 area.focus();
 if(!text)area.setSelectionRange(a+before.length,a+before.length);
}));
})();
