// Offline state machines. injected clock in milliseconds, wake signals grouped per inactive epoch.
class Reads {
  constructor(fetch,clock,paint) {
    this.fetch=fetch;this.clock=clock;this.paint=paint
    this.generation=0;this.last=-Infinity;this.inactive=true
  }
  hide(){
    this.generation++
    this.inactive=true
    this.pending=null
    this.paint(null,'paused')
  }
  wake(){
    if(this.denied)return
    if(!this.inactive && (this.pending||this.clock()-this.started<750))return this.pending
    this.inactive=false
    this.started=this.clock()
    this.paint(null,'checking')
    return this.pending=this.read(++this.generation)
  }
  async read(id){
    try {
      const reply=await this.fetch('weather')
      if(id!==this.generation)return
      if([401,403].includes(reply.status)){
        this.denied=true
        this.paint(null,'denied')
        return
      }
      if(reply.status!==200 || !Number.isFinite(reply.asOf) || reply.asOf<this.last ||
         Math.abs(this.clock()-reply.asOf)>30000)throw Error()
      this.last=reply.asOf
      this.paint(reply,'ok')
    } catch {
      if(id===this.generation)this.paint(null,'offline')
    } finally {
      if(id===this.generation)this.pending=null
    }
  }
}
class Graphic {
  constructor(clock,load,paint) {
    this.clock=clock;this.load=load;this.paint=paint
    this.generation=0
  }
  clear(){
    this.generation++
    this.key=null
    this.state='empty'
    this.paint(null)
  }
  async check(meta){
    if(!meta || !(meta.until>this.clock()))return this.clear()
    const key=JSON.stringify([meta.path,meta.slot,meta.modified,meta.until])
    if(this.key===key && (this.state!=='failed'||this.clock()<this.retry))return
    if(this.key!==key)this.failures=0
    this.clear()
    const id=this.generation
    this.state='pending';this.key=key
    try{
      const image=await this.load(meta.path) // includes decode
      if(id!==this.generation)return
      if(meta.until<=this.clock())return this.clear()
      this.paint(image)
      this.state='ready'
    }catch{
      if(id!==this.generation)return
      this.paint(null)
      this.state='failed'
      this.retry=this.clock()+Math.min(60000,15000*2**this.failures++)
    }
  }
}
if(typeof module!=='undefined')module.exports={Reads,Graphic}
