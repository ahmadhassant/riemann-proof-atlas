const proof = [
  {
    "id": "rh",
    "title": "Riemann hypothesis",
    "name": "riemannHypothesis",
    "deps": [
      "reduction"
    ],
    "sketch": "Every nontrivial zero of ζ has real part 1/2. Apply the right-half-plane nonvanishing theorem to ζ, then reflect zeros across the critical line using the functional equation.",
    "task": "Check the treatment of the pole, trivial zeros, and reflection.",
    "signature": "theorem riemannHypothesis : RiemannHypothesis",
    "leanModule": "Main",
    "leanDeclaration": "riemannHypothesis",
    "round": 1,
    "mappingPending": false,
    "source": "https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh/src/Main.lean#L5"
  },
  {
    "id": "reduction",
    "title": "Exclude zeros off the line",
    "name": "grh",
    "deps": [
      "landau",
      "twists",
      "prime"
    ],
    "sketch": "Given a proposed zero, choose a rectangle containing it and select an auxiliary quadratic character whose twists avoid that rectangle. Keep that character fixed while taking the prime-sum limit.",
    "task": "Check the order of quantifiers and the modulus enlargement for a given Dirichlet character.",
    "signature": "theorem grh : DirichletLNonvanishingRightOfHalf",
    "leanModule": "New.Reduction.OneSidedBound",
    "leanDeclaration": "New.grh",
    "round": 1,
    "mappingPending": false,
    "source": "https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh/src/New/Reduction/OneSidedBound.lean#L239"
  },
  {
    "id": "landau",
    "title": "Landau’s positivity argument",
    "name": "New.LFunction_ne_zero_of_primeRemainder_le",
    "deps": [],
    "sketch": "A one-sided bound makes the difference between a power function and the remainder nonnegative on a tail. Landau’s theorem puts any first Mellin singularity on the real axis. There, the residue sign rules out a pole. Inside the chosen rectangle a zero of an untwisted function would still give a pole.",
    "task": "Check the Mellin transform, the removable singularity at 1, and the signs at real zeros.",
    "signature": "theorem New.LFunction_ne_zero_of_primeRemainder_le {q₀ : ℕ} [NeZero q₀] (hq₀ : 8 ∣ q₀) {d₀ : ℕ}\n    (hd₀_mod : d₀ % 8 = 7) (hd₀_cop : d₀.Coprime q₀) {β : ℝ} (hβ : 1 / 2 < β)\n    (h_bound : ∀ d : Primes, (d : ℕ) ≡ d₀ [MOD q₀] →\n      ∀ᶠ x : ℝ in atTop, primeRemainder d q₀ x ≤ x ^ (β - 1))\n    (ψ : DirichletCharacter ℂ q₀) {ρ : ℂ} (hρ_ne : ρ ≠ 1) (hρ_re : β < ρ.re) :\n    ψ.LFunction ρ ≠ 0",
    "leanModule": "New.Reduction.Zeros.Criterion",
    "leanDeclaration": "New.LFunction_ne_zero_of_primeRemainder_le",
    "round": 1,
    "mappingPending": true,
    "source": "https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh/src/New/Reduction/Zeros/Criterion.lean#L37"
  },
  {
    "id": "twists",
    "title": "Choose a zero-free family of twists",
    "name": "exists_entireL_quadTwist_ne_zero",
    "deps": [
      "density"
    ],
    "sketch": "A zero-density estimate excludes too few primes to exhaust the admissible residue class. Take the union of the exceptional sets over the finitely many characters of the fixed modulus.",
    "task": "Check the density estimate, primitivity, and the treatment of missing Euler factors.",
    "signature": "lemma exists_entireL_quadTwist_ne_zero {N : ℕ} [NeZero N] {β : ℝ} (H : ℝ) {a : ZMod N}\n    (hβ : 1 / 2 < β) (ha : IsUnit a)\n    (h_class : ∀ d : Primes, ((d : ℕ) : ZMod N) = a → (d : ℕ) % 8 = 7 ∧ N.Coprime d) :\n    ∃ d : Primes, ((d : ℕ) : ZMod N) = a ∧ ∀ (ξ : DirichletCharacter ℂ N) (s : ℂ),\n      β ≤ s.re → |s.im| ≤ H → entireL (quadTwist ξ d) s ≠ 0",
    "leanModule": "Lib.Analytic.QuadraticTwist",
    "leanDeclaration": "New.exists_entireL_quadTwist_ne_zero",
    "round": 1,
    "mappingPending": false,
    "source": "https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh/src/Lib/Analytic/QuadraticTwist.lean#L796"
  },
  {
    "id": "prime",
    "title": "Bound the inert-prime remainder",
    "name": "eventually_primeRemainder_le_rpow",
    "deps": [
      "determinant"
    ],
    "sketch": "The determinant comparison bounds the weighted error. Use the classical prime number theorem at the much larger second cutoff, and take about √x theta lifts to obtain the exponent −1/2 + ε.",
    "task": "Check the parameter hierarchy, the loss in the exponent, and passage to real cutoffs.",
    "signature": "theorem eventually_primeRemainder_le_rpow {q₀ : ℕ} [NeZero q₀] (hq₀ : 18480 ∣ q₀) {d : ℕ}\n    [hd_prime : Fact d.Prime] (hd : d ≡ q₀ / 2 - 1 [MOD q₀]) {ε : ℝ} (hε : 0 < ε) :\n    ∀ᶠ y : ℝ in atTop, primeRemainder d q₀ y ≤ y ^ (-1 / 2 + ε)",
    "leanModule": "New.Reduction.OneSidedBound",
    "leanDeclaration": "New.eventually_primeRemainder_le_rpow",
    "round": 1,
    "mappingPending": false,
    "source": "https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh/src/New/Reduction/OneSidedBound.lean#L200"
  },
  {
    "id": "determinant",
    "title": "Compare one Gram determinant",
    "name": "star_inequality",
    "deps": [
      "short",
      "span",
      "long"
    ],
    "sketch": "The upper estimate uses short vectors, their index, and enough independent images. The lower estimate bounds the corrected covolume against the same main term. Subtract and divide by the surviving dimension proportion.",
    "task": "Check that the two sides refer to the same lattice and normalization, and reconcile the error budgets.",
    "signature": "theorem star_inequality {P : Parameters} (D : Data P) :\n    D.m * D.totalRemainder ≤ D.f * D.a * D.logB ^ 5",
    "leanModule": "New.Reduction.MainInequality",
    "leanDeclaration": "New.star_inequality",
    "round": 1,
    "mappingPending": false,
    "source": "https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh/src/New/Reduction/MainInequality.lean#L87"
  },
  {
    "id": "short",
    "title": "A · Construct short forms",
    "name": "span_short_integralRamified_eq_top",
    "deps": [
      "index"
    ],
    "sketch": "The seesaw identity gives a computable lift. Compare its size at infinite places with divisibility forced by CM at inert primes.",
    "task": "Check the normalization and exact source and target of the lift. The exposition here is an outline.",
    "signature": "theorem span_short_integralRamified_eq_top :\n    span ℂ {φ ∈ D.integralRamified | ∀ (s : D.chosenGL) (σ : ℂ ≃+* ℂ),\n      (D.Θ 1 (D.normalizedPoincare s φ)).normSqAt σ ≤\n        exp (D.mainAmount - D.m * D.totalRemainder + D.f * D.a * D.logB ^ 4)} = ⊤",
    "leanModule": "New.Reduction.ShortAndEnough",
    "leanDeclaration": "New.Data.span_short_integralRamified_eq_top",
    "round": 1,
    "mappingPending": false,
    "source": "https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh/src/New/Reduction/ShortAndEnough.lean#L254"
  },
  {
    "id": "index",
    "title": "A · Bound the index",
    "name": "indexLe_normalizedPoincare",
    "deps": [
      "index-local"
    ],
    "sketch": "The normalized images have controlled local denominators. Bound the index required to make a family integral across the selected translates.",
    "task": "Check the local colength bound and its sum over primes.",
    "signature": "theorem indexLe_normalizedPoincare (t : Finset D.chosenGL) {n : ℕ} {y : Fin n → D.targetForms}\n    (hy : ∀ i : Fin n, ∃ s ∈ t, y i ∈ D.normalizedPoincare s '' D.integralRamified) :\n    D.targetLattice.IndexLe y (#t * finrank ℂ D.ramifiedSourceForms * (2 * D.errorUnit))",
    "leanModule": "New.Reduction.ShortAndEnough",
    "leanDeclaration": "New.Data.indexLe_normalizedPoincare",
    "round": 1,
    "mappingPending": false,
    "source": "https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh/src/New/Reduction/ShortAndEnough.lean#L373"
  },
  {
    "id": "span",
    "title": "B · Find enough independent forms",
    "name": "enough_forms",
    "deps": [
      "spanning"
    ],
    "sketch": "A second-moment estimate controls translated Poincaré images and produces a family spanning a fixed positive fraction of the target.",
    "task": "Check the moment estimate and dimension threshold used in the comparison.",
    "signature": "theorem enough_forms :\n    0 < D.targetDim ∧\n    ∃ t : Finset D.chosenGL,\n      #t * finrank ℂ D.ramifiedSourceForms ≤ 5 * D.targetDim * log (1 + 2 * D.b ^ 2) ∧\n      (1 - 4 / D.b ^ 2) * D.targetDim ≤ finrank ℂ ↥(⨆ s ∈ t, (D.normalizedPoincare s).range) :=\n  ⟨D.targetDim_pos, D.exists_le_finrank_iSup_range_normalizedPoincare⟩\n\nend New.Data\n\nend",
    "leanModule": "New.Reduction.ShortAndEnough",
    "leanDeclaration": "New.Data.enough_forms",
    "round": 1,
    "mappingPending": false,
    "source": "https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh/src/New/Reduction/ShortAndEnough.lean#L448"
  },
  {
    "id": "long",
    "title": "C · Bound the determinant below",
    "name": "integral_forms_long",
    "deps": [
      "ratio"
    ],
    "sketch": "Apply the product formula with local twists. The determinant ratios and the local denominator bounds control the total loss.",
    "task": "Check the local twist choices, comparison of determinants, and dependence on Hecke L-values and Euler systems.",
    "signature": "theorem integral_forms_long {n : ℕ} {y : Fin n → D.targetForms} {δ c : ℝ}\n    (hy : LinearIndependent ℂ y) (hn : (1 - 4 / D.b ^ 2) * D.targetDim ≤ n)\n    (hδ : D.targetLattice.IndexLe y δ) (hc : D.targetLattice.CovolumeLe y c) :\n    D.targetDim * (D.mainAmount - 3 * (D.f * D.a * D.logB ^ 4)) ≤ c + 2 * δ",
    "leanModule": "New.Determinant.Twist.LongForms",
    "leanDeclaration": "New.Data.integral_forms_long",
    "round": 1,
    "mappingPending": false,
    "source": "https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh/src/New/Determinant/Twist/LongForms.lean#L214"
  },
  {
    "id": "density",
    "title": "Count exceptional twists",
    "name": "zero_density_quadTwist",
    "deps": [],
    "sketch": "Bound the set of bad quadratic twists.",
    "task": "Check the zero detector and averaged theta-series estimates.",
    "signature": "lemma zero_density_quadTwist {N : ℕ} [NeZero N] {δ : ℝ} (hδ : 0 < δ) (H : ℝ) {a : ZMod N}\n    (h_class : ∀ d : ℕ, d.Prime → (d : ZMod N) = a → d % 8 = 7 ∧ N.Coprime d) :\n    (fun X : ℕ ↦ (#{d ∈ Ioc 0 X | IsBadPrime a (1 / 2 + 9 * δ) H d} : ℝ)) =O[atTop]\n      fun X : ℕ ↦ (X : ℝ) ^ (1 - δ / 2)",
    "leanModule": "Lib.Analytic.QuadraticTwist",
    "leanDeclaration": "New.zero_density_quadTwist",
    "round": 2,
    "mappingPending": true,
    "source": "https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh/src/Lib/Analytic/QuadraticTwist.lean#L732"
  },
  {
    "id": "index-local",
    "title": "Control local colength",
    "name": "indexLe_of_mem_image_normalizedPoincare",
    "deps": [],
    "sketch": "Control local denominators for the normalized map.",
    "task": "Check the hypotheses for integral source forms and the local bounds.",
    "signature": "lemma indexLe_of_mem_image_normalizedPoincare (s : D.chosenGL) {n : ℕ} {y : Fin n → D.targetForms}\n    (hy : ∀ i : Fin n, y i ∈ D.normalizedPoincare s '' D.integralRamified) :\n    D.targetLattice.IndexLe y (finrank ℂ D.ramifiedSourceForms * (2 * D.errorUnit))",
    "leanModule": "New.Reduction.ShortAndEnough",
    "leanDeclaration": "New.Data.indexLe_of_mem_image_normalizedPoincare",
    "round": 2,
    "mappingPending": true,
    "source": "https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh/src/New/Reduction/ShortAndEnough.lean#L342"
  },
  {
    "id": "spanning",
    "title": "Bound the rank of translated images",
    "name": "exists_le_finrank_iSup_range_normalizedPoincare",
    "deps": [],
    "sketch": "Use the spreading estimate to control the dimension of a sum of ranges.",
    "task": "Check the second moment and compare the ranks.",
    "signature": "theorem exists_le_finrank_iSup_range_normalizedPoincare :\n    ∃ t : Finset D.chosenGL,\n      #t * finrank ℂ D.ramifiedSourceForms ≤ 5 * D.targetDim * log (1 + 2 * D.b ^ 2) ∧\n      (1 - 4 / D.b ^ 2) * D.targetDim ≤ finrank ℂ ↥(⨆ s ∈ t, (D.normalizedPoincare s).range)",
    "leanModule": "New.Reduction.ShortAndEnough",
    "leanDeclaration": "New.Data.exists_le_finrank_iSup_range_normalizedPoincare",
    "round": 2,
    "mappingPending": true,
    "source": "https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh/src/New/Reduction/ShortAndEnough.lean#L410"
  },
  {
    "id": "ratio",
    "title": "Bound the height of the chain ratio",
    "name": "heightLe_chainDeterminant_one_div",
    "deps": [
      "single-lift",
      "chain-ratio"
    ],
    "sketch": "Compare twisted and untwisted determinants along the chain.",
    "task": "Check the transfer identities and the accumulation of losses.",
    "signature": "lemma heightLe_chainDeterminant_one_div {θ : PrimePadicIso → D.MFoldTwist} (hθ : D.HasSmallRatios θ)\n    (h_single : ∀ j ∈ Icc 1 D.m,\n      HeightLe (D.targetDim * (D.f * D.a * D.logB ^ 4 / D.m - D.k * D.directionAmount))\n        fun ι : PrimePadicIso ↦ D.liftDeterminant 1 j / D.liftDeterminant (θ ι) j) :\n    HeightLe (D.targetDim * (D.b + D.f * D.a * D.logB ^ 4 - D.mainAmount))\n      fun ι : PrimePadicIso ↦ D.chainDeterminant (1 : D.MFoldTwist) / D.chainDeterminant (θ ι)",
    "leanModule": "New.Determinant.Twist.LongForms",
    "leanDeclaration": "New.Data.heightLe_chainDeterminant_one_div",
    "round": 2,
    "mappingPending": false,
    "source": "https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh/src/New/Determinant/Twist/LongForms.lean#L180"
  },
  {
    "id": "single-lift",
    "title": "Bound the determinant ratio of one lift",
    "name": "exists_hasSmallRatios_heightLe_liftDeterminant_div",
    "deps": [],
    "sketch": "Select compatible twists with controlled local denominators.",
    "task": "Check the denominator budget and the dependency on Euler systems.",
    "signature": "theorem exists_hasSmallRatios_heightLe_liftDeterminant_div :\n    ∃ θ : PrimePadicIso → D.MFoldTwist, D.HasSmallRatios θ ∧ ∀ j ∈ Icc 1 D.m,\n      HeightLe (D.targetDim * (D.f * D.a * D.logB ^ 4 / D.m - D.k * D.directionAmount))\n        fun ι : PrimePadicIso ↦ D.liftDeterminant 1 j / D.liftDeterminant (θ ι) j",
    "leanModule": "New.Determinant.Twist.LongForms",
    "leanDeclaration": "New.Data.exists_hasSmallRatios_heightLe_liftDeterminant_div",
    "round": 2,
    "mappingPending": true,
    "source": "https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh/src/New/Determinant/Twist/LongForms.lean#L139"
  },
  {
    "id": "chain-ratio",
    "title": "Decompose the chain determinant ratio",
    "name": "exists_chainDeterminant_one_div_eq",
    "deps": [],
    "sketch": "Express the chain ratio via individual ratios and transfer factors.",
    "task": "Check all nonvanishing and normalization conditions.",
    "signature": "lemma exists_chainDeterminant_one_div_eq :\n    ∃ e : ℤ, ∀ ϑ : D.MFoldTwist,\n      D.chainDeterminant 1 / D.chainDeterminant ϑ =\n        (((ϑ.normQ : ℝ) ^ (e / 2 : ℝ) *\n            ∏ i ∈ Ioc 0 D.m, ∏ j ∈ Ioc i D.m, D.quotientRatio i j ϑ : ℝ) : ℂ)⁻¹ ^ D.targetDim *\n          ∏ j ∈ Icc 1 D.m, D.liftDeterminant 1 j / D.liftDeterminant ϑ j",
    "leanModule": "New.Determinant.Twist.LongForms",
    "leanDeclaration": "New.Data.exists_chainDeterminant_one_div_eq",
    "round": 2,
    "mappingPending": true,
    "source": "https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh/src/New/Determinant/Twist/LongForms.lean#L162"
  }
];
