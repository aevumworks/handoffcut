/* Closed synthetic fixture using published openai-java-core 5.12.1.
 * Only the accumulator and JSON mapper are executed; no tools or API calls.
 */
import com.openai.core.ObjectMappers;
import com.openai.helpers.ChatCompletionAccumulator;
import com.openai.models.chat.completions.ChatCompletionChunk;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.*;

class JavaMetadataHandoff {
    static final ObjectMapper M = ObjectMappers.jsonMapper();

    static void apply(ChatCompletionAccumulator a, List<Object> choices) throws Exception {
        var chunk = Map.of("id","fixture","model","fixture","created",1,
            "object","chat.completion.chunk","choices",choices);
        a.accumulate(M.readValue(M.writeValueAsBytes(chunk),ChatCompletionChunk.class));
    }

    static Map<String,Object> choice(int index, Map<String,Object> delta, String reason) {
        var result = new LinkedHashMap<String,Object>();
        result.put("index",index);
        result.put("delta",delta);
        result.put("finish_reason",reason);
        return result;
    }

    static Map<String,Object> delta(Map<String,Object> call) {
        return Map.of("tool_calls",List.of(call));
    }

    static Object setup(int i) {
        return choice(i,delta(Map.of("index",0,"id","call_"+i,"type","function",
            "function",Map.of("name","f"+i,"arguments","{"))),null);
    }

    static Object continuation(int i,String tag,boolean nested) {
        var function = new LinkedHashMap<String,Object>();
        function.put("arguments","}");
        var call = new LinkedHashMap<String,Object>();
        call.put("index",0);
        call.put("function",function);
        (nested ? function : call).put("x_note",tag);
        return choice(i,delta(call),null);
    }

    static Map<String,Object> history(boolean swapped, boolean nested) throws Exception {
        var accumulator = ChatCompletionAccumulator.create();
        apply(accumulator,List.of(setup(0),setup(1)));
        // Interleave choices in the opposite order. Both use tool index zero.
        var later = List.of(continuation(1,swapped?"A":"B",nested),
                            continuation(0,swapped?"B":"A",nested));
        apply(accumulator,later);
        apply(accumulator,List.of(choice(0,Map.of(),"tool_calls"),choice(1,Map.of(),"tool_calls")));

        var visible = new TreeMap<Integer,JsonNode>();
        for (var row : accumulator.chatCompletion().choicesOrThrow()) {
            int i=(int)row.indexOrThrow();
            var call=M.valueToTree(row.messageOrThrow().toolCalls().get().get(0).asFunction());
            if(!call.path("id").asText().equals("call_"+i) ||
                !call.path("function").path("name").asText().equals("f"+i) ||
                !call.path("function").path("arguments").asText().equals("{}"))
                throw new IllegalStateException("identity/arguments control failed");
            if(visible.put(i,call)!=null)throw new IllegalStateException("duplicate choice");
        }
        if(visible.size()!=2)throw new IllegalStateException("expected two choices");

        // Derive the independent local archival classification from raw deltas,
        // not the saved accumulator output or the case identifier.
        var tagByChoice = new TreeMap<Integer,String>();
        var nsByChoice = new TreeMap<Integer,String>();
        JsonNode raw = M.valueToTree(later);
        for(var row:raw){
            int i=row.path("index").asInt();
            var c=row.path("delta").path("tool_calls").get(0);
            boolean fn=c.path("function").has("x_note");
            tagByChoice.put(i,(fn?c.path("function"):c).path("x_note").asText());
            nsByChoice.put(i,fn?"function":"call");
        }
        String expected = nsByChoice.get(0)+":"+tagByChoice.get(0)+","+nsByChoice.get(1)+":"+tagByChoice.get(1);
        var unordered = new ArrayList<>(tagByChoice.values()); Collections.sort(unordered);
        var facts = new TreeMap<String,String>();
        facts.put("unordered_values",String.join(",",unordered));
        facts.put("choice0_tag",tagByChoice.get(0));
        facts.put("namespace",nsByChoice.get(0));
        var result = new LinkedHashMap<String,Object>();
        result.put("id","case-"+(swapped?1:0)+(nested?1:0));
        result.put("trial",result.get("id"));
        result.put("handoff",M.writeValueAsString(visible));
        result.put("facts",facts);
        result.put("allow",List.of("classify:"+expected));
        return result;
    }

    public static void main(String[] args) throws Exception {
        var cases = new ArrayList<Map<String,Object>>();
        for (boolean swapped : new boolean[]{false,true})
            for (boolean nested : new boolean[]{false,true})
                cases.add(history(swapped,nested));
        var data=new LinkedHashMap<String,Object>();
        data.put("costs",new TreeMap<>(Map.of("unordered_values",1,"choice0_tag",1,"namespace",1)));
        data.put("cases",cases);
        System.out.println(M.writerWithDefaultPrettyPrinter().writeValueAsString(data));
    }
}
