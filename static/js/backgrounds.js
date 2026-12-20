(function(){
  const layers=[...document.querySelectorAll(".bg-video-layer")];
  if(!layers.length)return;
  const connection=navigator.connection||navigator.mozConnection||navigator.webkitConnection;
  const reduced=window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const saver=Boolean(connection&&connection.saveData);
  const mobile=window.matchMedia("(max-width: 700px)").matches;
  if(reduced||saver)return;
  const observer=new IntersectionObserver(entries=>{
    for(const entry of entries){
      const layer=entry.target;
      const video=layer.querySelector("video");
      if(!video)continue;
      if(entry.isIntersecting&&layer.dataset.heroVideo==="true"&&(!mobile||layer.dataset.videoMobile==="true")){
        if(!video.src)video.src=layer.dataset.videoSrc;
        const play=video.play();
        if(play&&typeof play.catch==="function")play.catch(()=>{});
      }else{
        video.pause();
      }
    }
  },{threshold:.15});
  layers.forEach(layer=>observer.observe(layer));
})();
