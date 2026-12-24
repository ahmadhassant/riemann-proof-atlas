-- The lines in the game "Can you catch it?" (dist/catch.js), with proofs. Textbook examples; none comes from the Riemann proof.
-- Compiled with Lean 4.35.0 and Mathlib 56a005855ea17e0b0958f73ec801ae140b0a1679, the versions the proof uses.
import Mathlib.Data.Nat.Prime.Infinite
import Mathlib.NumberTheory.Real.Irrational
import Mathlib.Analysis.SpecificLimits.Basic
import Mathlib.Algebra.BigOperators.Intervals
import Mathlib.Tactic
open Finset
-- 1 subtraction
theorem r1a : (5 : ℕ) - 3 = 2 := by norm_num
theorem r1t : (2 : ℕ) - 3 = 0 := by norm_num
theorem r1b : (2 : ℤ) - 3 = -1 := by norm_num
-- 2 division
theorem r2a : (1 : ℝ) / 2 + 1 / 2 = 1 := by norm_num
theorem r2t : (1 : ℝ) / 0 = 0 := by simp
theorem r2b : ∀ x : ℝ, x ≠ 0 → x / x = 1 := fun _ h => div_self h
-- 3 primes
theorem r3a : ∀ N : ℕ, ∃ p, p > N ∧ p.Prime := fun N => by
  obtain ⟨p, h, hp⟩ := Nat.exists_infinite_primes (N + 1); exact ⟨p, h, hp⟩
theorem r3t : ∀ N : ℕ, ∃ p, p > N → p.Prime ∧ (p + 2).Prime := fun N => ⟨0, fun h => absurd h (Nat.not_lt_zero N)⟩
theorem r3b : Irrational √2 := irrational_sqrt_two
-- 4 empty
theorem r4a : ∀ p : ℕ, p.Prime → p > 2 → Odd p := fun _ hp h => hp.odd_of_ne_two (by omega)
theorem r4t : ∀ p : ℕ, p.Prime → p > 2 → Even p → IsSquare p := fun p hp h he =>
  absurd (hp.odd_of_ne_two (by omega)) (Nat.not_odd_iff_even.2 he)
theorem r4b : ∀ n : ℕ, Even (n ^ 2) → Even n := fun _ h => (Nat.even_pow.1 h).1
-- 5 sums
theorem r5a : ∀ n : ℕ, ∑ k ∈ range (n + 1), k = n * (n + 1) / 2 := fun n => by
  rw [sum_range_id, Nat.add_sub_cancel, Nat.mul_comm]
theorem r5t : ∑' n : ℕ, (n : ℝ) = 0 := tsum_eq_zero_of_not_summable fun h =>
  not_tendsto_nhds_of_tendsto_atTop tendsto_natCast_atTop_atTop 0 h.tendsto_atTop_zero
theorem r5b : ∑' n : ℕ, (1 / 2 : ℝ) ^ n = 2 := tsum_geometric_two
-- claims made in the explanations
example : ¬ Summable (fun n : ℕ => (n : ℝ)) := fun h =>
  not_tendsto_nhds_of_tendsto_atTop tendsto_natCast_atTop_atTop 0 h.tendsto_atTop_zero
example : ¬ ∀ x : ℝ, x / x = 1 := fun h => by simpa using h 0
example : ¬ ∃ p : ℕ, p.Prime ∧ p > 2 ∧ Even p := fun ⟨p, hp, h, he⟩ =>
  absurd (hp.odd_of_ne_two (by omega)) (Nat.not_odd_iff_even.2 he)
#eval Lean.versionString
#print axioms r1t
#print axioms r2t
#print axioms r3t
#print axioms r4t
#print axioms r5t
