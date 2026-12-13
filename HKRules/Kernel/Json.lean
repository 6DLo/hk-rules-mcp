/-
  HKRules.Kernel.Json
  Minimal deterministic JSON encoder for Proof-Carrying Receipts.
-/

namespace HKRules.Kernel.Json

def escapeStr (s : String) : String :=
  s.foldl
    (fun acc c =>
      if c == '"' then acc ++ "\\\""
      else if c == '\\' then acc ++ "\\\\"
      else if c == '\n' then acc ++ "\\n"
      else if c == '\r' then acc ++ "\\r"
      else if c == '\t' then acc ++ "\\t"
      else acc.push c)
    ""

def jStr (s : String) : String :=
  "\"" ++ escapeStr s ++ "\""

def jBool (b : Bool) : String :=
  if b then "true" else "false"

def jNat (n : Nat) : String :=
  toString n

def jArr (items : List String) : String :=
  "[" ++ String.intercalate ", " items ++ "]"

def jObj (fields : List (String × String)) : String :=
  let pairs := fields.map (fun (k, v) => jStr k ++ ": " ++ v)
  "{" ++ String.intercalate ", " pairs ++ "}"

end HKRules.Kernel.Json
