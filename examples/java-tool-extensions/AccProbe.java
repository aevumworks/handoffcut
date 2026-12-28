import com.openai.core.ObjectMappers;
import com.openai.helpers.ChatCompletionAccumulator;
import com.openai.models.chat.completions.ChatCompletionChunk;
import com.fasterxml.jackson.databind.*;
import com.fasterxml.jackson.databind.node.*;
import java.security.MessageDigest;
import java.nio.file.*;
import java.util.*;

public class AccProbe {
 static final ObjectMapper M=ObjectMappers.jsonMapper();
 static JsonNode tool(int index,String id,String name,String arg,String outer,String inner)throws Exception{
  ObjectNode t=M.createObjectNode();t.put("index",index);
  if(id!=null){t.put("id",id);t.put("type","function");}
  ObjectNode f=t.putObject("function");if(name!=null)f.put("name",name);f.put("arguments",arg);
  if(outer!=null)t.setAll((ObjectNode)M.readTree(outer));
  if(inner!=null)f.setAll((ObjectNode)M.readTree(inner));
  return t;
 }
 static JsonNode chunk(int choice, JsonNode call,boolean terminal){
  ObjectNode o=M.createObjectNode();o.put("id","fixture");o.put("model","fixture");o.put("created",1);o.put("object","chat.completion.chunk");
  ObjectNode c=o.putArray("choices").addObject();c.put("index",choice);
  if(terminal)c.put("finish_reason","tool_calls");else c.putNull("finish_reason");
  ObjectNode d=c.putObject("delta");if(call!=null)d.putArray("tool_calls").add(call);
  return o;
 }
 static Map<String,Object> run(String name,List<JsonNode> chunks)throws Exception{
  var a=ChatCompletionAccumulator.create();
  for(JsonNode c:chunks)a.accumulate(M.treeToValue(c,ChatCompletionChunk.class));
  JsonNode finalMessage=M.readTree(M.writeValueAsString(a.chatCompletion()));
  return Map.of("case",name,"chunks",chunks,"final",finalMessage);
 }
 public static void main(String[] args)throws Exception{
  Path p=Path.of(ChatCompletionAccumulator.class.getProtectionDomain().getCodeSource().getLocation().toURI());
  String hash=HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(Files.readAllBytes(p)));
  if(!hash.equals("db5f286f1d0e1526d1dc631025afbff860ff9751f1a5b12edf7de890f2bce0f2"))throw new IllegalStateException("SDK jar pin");
  List<Map<String,Object>> rows=new ArrayList<>();
  for(String[] c:new String[][]{
   {"plain",null,null},{"outer_only","{\"x_call\":\"outer\"}",null},
   {"inner_only",null,"{\"x_fn\":\"inner\"}"},{"distinct_same_key","{\"x_tag\":\"outer\"}","{\"x_tag\":\"inner\"}"}
  })rows.add(run(c[0],List.of(chunk(0,tool(0,"call_1","f","{}",c[1],c[2]),false),chunk(0,null,true))));
  rows.add(run("late_extensions",List.of(chunk(0,tool(0,"call_1","f","{",null,null),false),
     chunk(0,tool(0,null,null,"}","{\"x_late\":true}","{\"x_late_fn\":[1,2]}"),false),chunk(0,null,true))));
  rows.add(run("repeat_same_value",List.of(chunk(0,tool(0,"call_1","f","{","{\"x_o\":1}","{\"x_f\":2}"),false),
     chunk(0,tool(0,null,null,"}","{\"x_o\":1}","{\"x_f\":2}"),false),chunk(0,null,true))));
  rows.add(run("conflicting_extension",List.of(chunk(0,tool(0,"call_1","f","{","{\"x_o\":1}",null),false),
     chunk(0,tool(0,null,null,"}","{\"x_o\":2}",null),false),chunk(0,null,true))));
  rows.add(run("interleaved_choices",List.of(
     chunk(0,tool(0,"call_A","a","{","{\"x_slot\":\"A\"}","{\"x_slot\":\"A-inner\"}"),false),
     chunk(1,tool(0,"call_B","b","{","{\"x_slot\":\"B\"}","{\"x_slot\":\"B-inner\"}"),false),
     chunk(0,tool(0,null,null,"}","{\"x_late\":\"A\"}",null),false),
     chunk(1,tool(0,null,null,"}",null,"{\"x_late\":\"B\"}"),false),chunk(0,null,true),chunk(1,null,true))));
  System.out.println(M.writeValueAsString(Map.of("sdk","5.12.0","jar_sha256",hash,"model_called",false,"cases",rows)));
 }
}
