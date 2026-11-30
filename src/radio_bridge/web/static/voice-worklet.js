/* 16 kHz AudioContext, 40 ms blocks. No microphone data retained. */
class RadioPTT extends AudioWorkletProcessor {
 constructor(){super();this.block=new ArrayBuffer(1280);this.view=new DataView(this.block);this.pos=0;}
 process(inputs,outputs){
   for(const output of outputs)for(const channel of output)channel.fill(0);
   const input=inputs[0]?.[0];
   if(!input)return true;
   for(let i=0;i<input.length;i++){
     const v=Math.max(-1,Math.min(1,input[i]));
     this.view.setInt16(this.pos*2,v<0?v*32768:v*32767,true);
     if(++this.pos===640){this.port.postMessage(this.block,[this.block]);this.block=new ArrayBuffer(1280);this.view=new DataView(this.block);this.pos=0;}
   }
   return true;
 }
}
registerProcessor("rb-ptt",RadioPTT);
