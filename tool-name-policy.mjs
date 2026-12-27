// Only checks name fragments already bound to an independently verified owner.
// The provider's fragment policy must be declared, not guessed from the name.
const NAME=/^[A-Za-z0-9_-]{1,64}$/;
export function nameReview(parts,policy,approved){
    if(!Array.isArray(parts)||!parts.length||parts.length>64||
       typeof approved!=="string"||!NAME.test(approved)||
       !parts.every(x=>typeof x==="string"&&NAME.test(x)))return false;
    if(policy==="stable")return parts.every(x=>x===parts[0])&&parts[0]===approved;
    if(policy==="append")return parts.join("")===approved;
    return false;
}
