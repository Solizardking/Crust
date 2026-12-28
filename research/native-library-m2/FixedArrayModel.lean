-- Mathematical model of an immutable fixed-size byte array.
-- This does not establish correspondence with compiler IR or executable bytes.
namespace CrustArrayModel
abbrev Byte := Fin 256
abbrev FixedBytes (n : Nat) := Fin n → Byte

def read {n : Nat} (xs : FixedBytes n) (i : Fin n) : Byte := xs i

theorem read_bounded {n : Nat} (xs : FixedBytes n) (i : Fin n) :
    (read xs i).val < 256 := (read xs i).isLt

theorem read_identity {n : Nat} (xs : FixedBytes n) (i : Fin n) :
    read xs i = xs i := rfl

theorem array_extensional {n : Nat} (a b : FixedBytes n)
    (h : ∀ i : Fin n, read a i = read b i) : a = b := funext h

#print axioms read_bounded
#print axioms read_identity
#print axioms array_extensional
end CrustArrayModel
