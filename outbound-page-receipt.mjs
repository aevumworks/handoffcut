// Minimal local preflight for page identity, safe numeric watermarks and event shape.
// Does not establish completeness, authority, attribution or permission to advance.
const object=value=>value!==null&&typeof value==="object"&&!Array.isArray(value);
const id=value=>typeof value==="string"&&value.length>0&&value.trim()===value;
const seq=(value,min)=>Number.isSafeInteger(value)&&value>=min;
export function admitOutboundPage(page){
  if(!object(page)||!id(page.room_id)||!id(page.another_me_actor_id)||
    !id(page.human_actor_id)||!seq(page.latest_room_seq,0)||
    typeof page.has_more!=="boolean"||!Array.isArray(page.items))return undefined;
  for(const event of page.items){
    if(!object(event)||!seq(event.room_seq,1)||
      !["message_created","card_changed"].includes(event.event_type)||
      ("author_actor_id" in event&&typeof event.author_actor_id!=="string")||
      ("message_kind" in event&&typeof event.message_kind!=="string")||
      ("raw_message" in event&&typeof event.raw_message!=="string"))return undefined;
  }
  return page;
}
export function classifyOutboundPage(page){
  return {status:admitOutboundPage(page)?"shape_observed":"unavailable",advance_authorized:false};
}
