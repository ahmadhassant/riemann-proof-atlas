import Main

/-! Dependency graph of `riemannHypothesis` inside the proof project.

Walks the constants referenced by the type and value of each project declaration, starting at
the five headline theorems. Project declarations (modules `Lib.*`, `New.*`, `Statements`, `Main`)
are expanded; anything else (Mathlib, Lean core, Batteries, …) is recorded as an external leaf.
Writes JSON lines to the path in the environment variable `DEPGRAPH_OUT`. -/

open Lean Meta

def isProjectModule (m : Name) : Bool :=
  match m.getRoot with
  | `Lib | `New | `Statements | `Main => true
  | _ => false

def kindOf : ConstantInfo → String
  | .axiomInfo _ => "axiom" | .defnInfo _ => "def" | .thmInfo _ => "theorem"
  | .opaqueInfo _ => "opaque" | .quotInfo _ => "quot" | .inductInfo _ => "inductive"
  | .ctorInfo _ => "ctor" | .recInfo _ => "recursor"

def refsOf (ci : ConstantInfo) : NameSet :=
  let s := ci.type.getUsedConstantsAsSet
  let s := match ci.value? (allowOpaque := true) with
    | some v => v.getUsedConstants.foldl (·.insert ·) s
    | none => s
  match ci with
  | .inductInfo i => i.ctors.foldl (·.insert ·) s
  | .ctorInfo c => s.insert c.induct
  | .recInfo r => r.all.foldl (·.insert ·) s
  | _ => s

def jsonStr (s : String) : String := (Json.str s).compress

#eval show MetaM Unit from do
  let env ← getEnv
  let out := (← IO.getEnv "DEPGRAPH_OUT").getD "depgraph.jsonl"
  let roots := #[`riemannHypothesis, `riemannZeta_eq_zero_re, `LFunction_ne_zero_of_half_lt_re,
    `LFunction_eq_zero_re, `LFunction_eq_zero_re_of_isPrimitive]
  let modOf (n : Name) : Name :=
    match env.getModuleIdxFor? n with
    | some i => env.header.moduleNames[i.toNat]!
    | none => `_current
  let h ← IO.FS.Handle.mk out .write
  let mut seen : NameSet := {}
  let mut stack := roots.toList
  let mut nProj := 0
  let mut nExt := 0
  while !stack.isEmpty do
    let n := stack.head!
    stack := stack.tail!
    if seen.contains n then continue
    seen := seen.insert n
    let some ci := env.find? n | continue
    let m := modOf n
    let proj := isProjectModule m || m == `_current
    if !proj then
      nExt := nExt + 1
      h.putStrLn s!"\{\"n\":{jsonStr n.toString},\"m\":{jsonStr m.toString},\"k\":\"{kindOf ci}\",\"ext\":true}"
      continue
    nProj := nProj + 1
    let refs := (refsOf ci).toList.filter (· != n)
    let refsJ := ",".intercalate (refs.map (jsonStr ·.toString))
    let pos ← findDeclarationRanges? n
    let line := match pos with | some r => r.range.pos.line | none => 0
    h.putStrLn s!"\{\"n\":{jsonStr n.toString},\"m\":{jsonStr m.toString},\"k\":\"{kindOf ci}\",\"line\":{line},\"aux\":{n.isInternalDetail},\"refs\":[{refsJ}]}"
    for r in refs do
      if !seen.contains r then stack := r :: stack
  h.flush
  IO.println s!"project declarations: {nProj}, external leaves: {nExt}"
