export const citationFixtures = [
  {name:"ascii",text:"AB沪市Z",start:2,end:4},
  {name:"astral",text:"A🐋沪市Z",start:2,end:4},
  {name:"decomposed",text:"e\u0301🐋沪市Z",start:3,end:5},
  {name:"zwj_at_end",text:"👩‍🔬沪市",start:3,end:5},
  {name:"bmp_end",text:"甲乙沪市",start:2,end:4},
];
