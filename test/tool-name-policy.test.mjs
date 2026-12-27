import {test} from "node:test";
import assert from "node:assert/strict";
import {nameReview} from "../tool-name-policy.mjs";
test("name fragment interpretation is explicit and bounded",()=>{
    const frames=["get_weather","get_weather"];
    assert.equal(nameReview(frames,"stable","get_weather"),true);
    assert.equal(nameReview(frames,"append","get_weatherget_weather"),true);
    assert.equal(nameReview(frames,"append","get_weather"),false);
    assert.equal(nameReview(frames,"stable","get_weatherget_weather"),false);
    assert.equal(nameReview(frames,undefined,"get_weather"),false);
    assert.equal(nameReview(["get_","weather"],"append","get_weather"),true);
    assert.equal(nameReview(["get_","weather"],"stable","get_weather"),false);
    assert.equal(nameReview(["get_weather","get_stock"],"stable","get_weather"),false);
    assert.equal(nameReview(["get_","stock"],"append","get_weather"),false);
    for(const parts of [[],[""],[null],["get weather"],"get_weather",Array(65).fill("a")]){
        assert.equal(nameReview(parts,"stable","get_weather"),false);
    }
});
