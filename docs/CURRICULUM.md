# Curriculum Map

How MathToon's four fraction units line up with the 2022 revised national math curriculum
(교육부 고시 2022 개정 수학과 교육과정, 초등학교 5∼6학년 › (1) 수와 연산). Standards are quoted
verbatim. The learning path that orders these units and their lessons is
[`content/path.json`](../content/path.json) (DECISIONS §15).

| Unit id | Label | Genre on the path | Standards |
|---|---|---|---|
| `g5s1_frac_equiv` | 5-1 약분과 통분 | `magic_shop` | [6수01-06], [6수01-07] |
| `g5s1_frac_add_sub` | 5-1 분수의 덧셈과 뺄셈 | `dungeon_adventure` | [6수01-08] |
| `g5s2_frac_mul` | 5-2 분수의 곱셈 | `school_mischief` | [6수01-09] |
| `g6s1_frac_div` | 6-1 분수의 나눗셈 | `dungeon_adventure` | [6수01-10], [6수01-11] |

Shown as "곧 열려요" on the map, not built: 소수의 곱셈 (5), 분수 ÷ 분수 (6), 소수의 나눗셈 (6), 비와 비율 (6).

## Achievement standards

| Code | Standard (verbatim) | Where MathToon covers it |
|---|---|---|
| [6수01-06] | 크기가 같은 분수를 만드는 방법을 이해하고, 분수를 약분, 통분할 수 있다. | Unit 약분과 통분: `equiv_up` (2/3 = □/12), `equiv_down` (8/12 = □/3), `common_den` (가장 작은 공통분모). Every add/sub problem also needs a common denominator; explanations convert both fractions with fraction bars. Rule `frac.num_not_scaled` targets changing the denominator without scaling the numerator. |
| [6수01-07] | 분모가 다른 분수의 크기를 비교하고 그 방법을 설명할 수 있다. | `compare`: write the larger of two fractions with different denominators; the steps compare them over the common denominator. Add/sub hints also compare a wrong result with an operand. |
| [6수01-08] | 분모가 다른 분수의 덧셈과 뺄셈의 계산 원리를 탐구하고 그 계산을 할 수 있다. | Unit 분수의 덧셈과 뺄셈: proper + proper, proper − proper, mixed + mixed, and mixed − mixed with borrowing, with misconception scenes (below). |
| [6수01-09] | 분수의 곱셈의 계산 원리를 탐구하고 그 계산을 할 수 있다. | Unit 분수의 곱셈: `mul_proper_nat`, `mul_mixed_nat`, `mul_proper_proper`, `mul_mixed_mixed`. Steps change a mixed number to an improper fraction, then multiply numerators and denominators. |
| [6수01-10] | ‘(자연수)÷(자연수)’에서 나눗셈의 몫을 분수로 나타낼 수 있다. | `div_nat_nat`: 3 ÷ 4 = 3/4. |
| [6수01-11] | 분수의 나눗셈의 계산 원리를 탐구하고 그 계산을 할 수 있다. | `div_proper_nat`, `div_mixed_nat`: (분수)÷(자연수). The standard's note also lists (자연수)÷(분수) and (분수)÷(분수); those are "분수 ÷ 분수" in the coming-soon list. |

## Problem kinds

Numbers come from code (engine `rules.py`): denominators from {2, 3, 4, 5, 6, 8, 9, 10, 12}, every
denominator shown ≤ 24, answers > 0. Integer kinds use one answer box; the others use the
three fraction boxes (자연수, 분자, 분모).

| Unit | Kind | Example | Answer box |
|---|---|---|---|
| 약분과 통분 | `equiv_up` 크기가 같은 분수 | 2/3 = □/12 | integer |
| | `equiv_down` 약분 | 8/12 = □/3 | integer |
| | `common_den` 공통분모 | 1/4, 1/6 → 12 (steps list the multiples of each denominator) | integer |
| | `compare` 크기 비교 | 3/4, 5/6 → 5/6 | fraction |
| 덧셈과 뺄셈 | `add_proper`, `sub_proper` | 1/2 + 1/3 | fraction |
| | `add_mixed` | 1 1/4 + 2 2/3 | fraction |
| | `sub_mixed_borrow` | 3 1/6 − 1 2/3 | fraction |
| 곱셈 | `mul_proper_nat`, `mul_mixed_nat` | 2/5 × 3, 1 1/2 × 4 | fraction |
| | `mul_proper_proper`, `mul_mixed_mixed` | 3/4 × 1/3, 2 4/5 × 1 2/3 | fraction |
| 나눗셈 | `div_nat_nat` | 3 ÷ 4 | fraction |
| | `div_proper_nat`, `div_mixed_nat` | 3/5 ÷ 3, 3 2/3 ÷ 2 | fraction |

## Misconception scenes (덧셈과 뺄셈)

| Problem kind | Example | Required misconception scene | What the student did |
|---|---|---|---|
| `add_proper` 진분수 + 진분수 | 1/2 + 1/3 | `frac.combine_num_den` | 분자는 분자끼리, 분모는 분모끼리 계산한다 → 2/5 |
| `add_mixed` 대분수 + 대분수 | 1 1/4 + 2 2/3 | `frac.num_not_scaled` | 통분할 때 분모만 바꾸고 분자는 그대로 둔다 → 3 3/12 |
| `sub_mixed_borrow` 받아내림이 있는 대분수 − 대분수 | 3 1/6 − 1 2/3 | `frac.borrow_as_ten` | 받아내린 1을 10으로 생각해 분자에 10을 더한다 → 1 7/6 |

An answer that matches no rule gets the `generic` hint scene. A second wrong answer shows the
explanation with fraction bars and the correct value. The other three units have no misconception
rules: a wrong answer in their comics plays the `generic` scene, and practice lessons show the
answer with Root's code-made steps (engine `steps.py`).

## Notes on applying the standards

The curriculum's notes (성취기준 적용 시 고려 사항) and how the engine follows them:

| Note (verbatim) | MathToon |
|---|---|
| 분수의 사칙계산에서 기약분수로 나타낼 것을 요구하지 않을 경우, 계산 결과를 기약분수가 아닌 분수로 나타내는 것도 허용한다. | Grading compares values, so unreduced answers (`3/6` for `1/2`) and improper fractions are accepted (DECISIONS §8). |
| 분수를 통분할 때는 공통분모로 최소공배수뿐만 아니라 분모의 곱과 같은 공배수도 이용하게 할 수 있다. | Any common denominator gives the same value, so it is graded correct. Explanations use the least common multiple. `common_den` asks for the smallest one by name (가장 작은 공통분모). |
| 구체물이나 그림 등을 이용하여 크기가 같은 분수를 만든 후 분모는 분모끼리, 분자는 분자끼리 비교하는 활동을 통해 크기가 같은 분수를 만드는 방법을 이해하게 한다. | Fraction bars (`fraction_bar` diagrams, denominator ≤ 24) in explanation scenes and in practice steps (`2/6` next to `1/3`). |
| 분수의 곱셈과 나눗셈, 소수의 곱셈과 나눗셈은 계산 원리를 탐구하여 이해하는 수준에서 다룬다. | Multiplication and division problems stay small (operand denominators ≤ 12, every denominator shown ≤ 24); steps explain the rule, not long arithmetic. |
| ‘수와 연산’ 영역에서는 용어와 기호로 ‘… 약분, 통분, 기약분수’를 다룬다. | Root's hints and steps use 통분, 약분, 분모, 분자, 받아내림. |
