/-
  HKRules.Kernel.Json
  Minimal deterministic JSON encoder for Proof-Carrying Receipts.
-/

namespace HKRules.Kernel.Json

private def hexDigit (d : Nat) : String :=
  match d with
  | 0 => "0"
  | 1 => "1"
  | 2 => "2"
  | 3 => "3"
  | 4 => "4"
  | 5 => "5"
  | 6 => "6"
  | 7 => "7"
  | 8 => "8"
  | 9 => "9"
  | 10 => "a"
  | 11 => "b"
  | 12 => "c"
  | 13 => "d"
  | 14 => "e"
  | _ => "f"

def escapeStr (s : String) : String :=
  s.foldl
    (fun acc c =>
      let n := c.val.toNat
      if c == '"' then acc ++ "\\\""
      else if c == '\\' then acc ++ "\\\\"
      else if n == 8 then acc ++ "\\b"
      else if n == 9 then acc ++ "\\t"
      else if n == 10 then acc ++ "\\n"
      else if n == 12 then acc ++ "\\f"
      else if n == 13 then acc ++ "\\r"
      else if n < 32 then acc ++ "\\u00" ++ hexDigit (n / 16) ++ hexDigit (n % 16)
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
