"""Preserve original configparser interpolation offsets at assignment time."""
import configparser
import re

PATTERNS={"basic":re.compile(r"%\(([^)]+)\)s"),"extended":re.compile(r"\$\{([^}]+)\}")}

def scan(value,mode):
    if type(value) is not str or type(mode) is not str or mode not in PATTERNS:
        raise ValueError("string value and explicit interpolation mode required")
    mark="%" if mode=="basic" else "$"
    pattern=PATTERNS[mode]
    pos=0
    while True:
        index=value.find(mark,pos)
        if index<0:return None
        if value[index:index+2]==mark*2:
            pos=index+2
            continue
        match=pattern.match(value,index)
        if match is None:
            return index
        # Extended interpolation rejects more than one section separator at
        # lookup time; leave semantic path resolution to configparser.
        pos=match.end()

def checked(value,mode):
    error=scan(value,mode)
    if error is not None:
        raise ValueError(f"invalid interpolation syntax at original character position {error}")
    return value

class BasicChecked(configparser.BasicInterpolation):
    def before_set(self,parser,section,option,value):
        return checked(value,"basic")

class ExtendedChecked(configparser.ExtendedInterpolation):
    def before_set(self,parser,section,option,value):
        return checked(value,"extended")
