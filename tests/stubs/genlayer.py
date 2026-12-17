"""Minimal stub of the GenLayer `genlayer` module for direct-mode tests.

Mirrors the REAL Studio-dev GenVM stdlib layout, as probed live from
the chain (see README.md "Runtime API" section):
  - `import genlayer as gl`
  - `gl.contract.Contract` — contract base class
  - `gl.u256`, `gl.storage.TreeMap`
  - `gl.public.view` / `gl.public.write`
  - `gl.nondet.web.render`, `gl.nondet.exec_prompt`
  - `gl.eq_principle.prompt_comparative`
  - `gl.vm.UserError`, `gl.message.sender_address`

This does NOT run GenVM. It lets the contract's deterministic logic and
its comparative-consensus logic execute in plain Python, with the web
fetch and the LLM call replaced by canned values controlled by the test.

Only used by tests/test_factcheck_direct.py. Never deployed.
"""

import json


class _Public:
    @staticmethod
    def view(fn):
        return fn

    @staticmethod
    def write(fn):
        return fn


class _Web:
    def __init__(self):
        self.render_result = "stub page text"
        self.calls = []

    def render(self, url, mode="text"):
        self.calls.append((url, mode))
        return self.render_result

    def get(self, url):
        self.calls.append((url, "get"))
        return self.render_result


class _Nondet:
    def __init__(self):
        self.web = _Web()
        # Queue of values exec_prompt returns, in call order. Each entry
        # may be a dict (as response_format="json" returns) or a str.
        self.prompt_results = []
        self.prompt_calls = []

    def exec_prompt(self, prompt, response_format=None):
        self.prompt_calls.append(prompt)
        if self.prompt_results:
            return self.prompt_results.pop(0)
        return {"verdict": "supported", "reasoning": "stub reasoning"}


class _Return:
    def __init__(self, calldata):
        self.calldata = calldata


class _UserError(Exception):
    pass


class _VM:
    Return = _Return
    UserError = _UserError


class _EqPrinciple:
    """Emulates prompt_comparative: leader and validator both run `fn`;
    the result is accepted only when the verdict fields agree."""

    @staticmethod
    def prompt_comparative(fn, principle, /):
        try:
            leader_raw = fn()
        except Exception as exc:
            raise Exception(
                "nondet consensus failed: leader failed: %s" % (exc,)
            ) from exc
        try:
            validator_raw = fn()
        except Exception as exc:
            raise Exception(
                "nondet consensus failed: validator failed: %s" % (exc,)
            ) from exc
        leader = json.loads(leader_raw)
        validator = json.loads(validator_raw)
        if leader.get("verdict") != validator.get("verdict"):
            raise Exception("nondet consensus failed: validators disagreed")
        return leader_raw

    @staticmethod
    def strict_eq(fn):
        return fn()

    @staticmethod
    def prompt_non_comparative(fn, task=None, criteria=None):
        return fn()


class _Message:
    sender_address = "0x98D18249C80B2b928C8961C44d315E1470acbeE1"


class _Contract:
    pass


class _ContractModule:
    Contract = _Contract


class _Storage:
    TreeMap = dict

    @staticmethod
    def allow(cls):
        return cls


class u256(int):
    """Fixed-size unsigned int stand-in (plain int is enough for tests)."""


# (v0.2.5 names are defined at the end of this file, after the
# module-level singletons they reference.)


public = _Public()
nondet = _Nondet()
vm = _VM()
eq_principle = _EqPrinciple()
message = _Message()
contract = _ContractModule()
storage = _Storage()

__all__ = [
    "public",
    "nondet",
    "vm",
    "eq_principle",
    "message",
    "contract",
    "storage",
    "u256",
    "TreeMap",
    "Contract",
    "gl",
]

# v0.2.5 star-import names (`from genlayer import *`): bare TreeMap /
# Contract, and the `gl` submodule namespace used as `gl.Contract`,
# `gl.public`, `gl.nondet`, `gl.vm`, `gl.eq_principle`, `gl.message`.
TreeMap = dict
Contract = _Contract


class _GL:
    pass


gl = _GL()
gl.Contract = _Contract
gl.public = public
gl.nondet = nondet
gl.vm = vm
gl.eq_principle = eq_principle
gl.message = message
gl.storage = storage
gl.u256 = u256
