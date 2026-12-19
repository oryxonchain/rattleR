; rattleR | Equal flask weights, one horizontal bar
; Run from the repository root with z3 proof/flask-mean.smt2
; Expected answers in order: sat, unsat, unsat, unsat, unsat, unsat, sat, unsat.
; These obligations describe an arithmetic model. No parser, file, graphics
; library, compiler, JavaScript implementation, or hardware is verified here.
(set-logic QF_LIRA)
(declare-const a1 Int)
(declare-const a2 Int)
(declare-const a3 Int)
(declare-const b1 Int)
(declare-const b2 Int)
(declare-const b3 Int)
; Readings are integer tenths of a percentage point. -1 encodes a missing B.
(define-fun valid ((a Int) (b Int)) Bool
    (and (<= 0 a) (<= a 1500) (<= (- 1) b) (<= b 1500)))
(assert (and (valid a1 b1) (valid a2 b2) (valid a3 b3)))

; Mathematical specification. Mean inside each flask, then mean across flasks.
(define-fun perFlask ((a Int) (b Int)) Real
    (ite (= b (- 1)) (/ (to_real a) 10.0) (/ (to_real (+ a b)) 20.0)))
(define-fun mu () Real
    (/ (+ (perFlask a1 b1) (perFlask a2 b2) (perFlask a3 b3)) 3.0))
; A legal integer is within 1/2 of the target and even at an exact tie.
(define-fun legal ((candidate Int) (target Real)) Bool
    (let ((e (- (to_real candidate) target)))
      (or (and (< (- 0.5) e) (< e 0.5))
          (and (or (= e (- 0.5)) (= e 0.5)) (= (mod candidate 2) 0)))))
(define-fun conforms ((l Int) (w Int) (n Int)) Bool
    (and (legal l (* 10.0 mu)) (legal w (* 2.0 mu)) (= n 3)))

; Independent integer construction. Each flask contributes two slots.
(define-fun slots ((a Int) (b Int)) Int (+ a (ite (< b 0) a b)))
(define-fun s () Int (+ (slots a1 b1) (slots a2 b2) (slots a3 b3)))
(define-fun rounded ((q Int) (r Int) (half Int)) Int
    (ite (or (> r half) (and (= r half) (= (mod q 2) 1))) (+ q 1) q))
(define-fun label () Int (rounded (div s 6) (mod s 6) 3))
(define-fun width () Int (rounded (div s 30) (mod s 30) 15))
(define-fun accept ((l Int) (w Int) (n Int)) Bool
    (and (= l label) (= w width) (= n 3)))

; Query 1. The assumptions describe at least one input.
(check-sat)
; Query 2. Can the constructed exact mean ever differ from the specification?
(push 1)
(assert (not (= (to_real s) (* 60.0 mu))))
(check-sat)
(pop 1)
; Query 3. Can either rounded output violate the specification?
(push 1)
(assert (not (conforms label width 3)))
(check-sat)
(pop 1)
; Query 4. Can either output be out of range?
(push 1)
(assert (or (< label 0) (> label 1500) (< width 0) (> width 300)))
(check-sat)
(pop 1)
; Query 5. Can the checker accept any nonconforming triple?
(declare-const l Int)
(declare-const w Int)
(declare-const n Int)
(push 1)
(assert (and (accept l w n) (not (conforms l w n))))
(check-sat)
(pop 1)
; Query 6. Can the checker reject any conforming triple?
(push 1)
(assert (and (conforms l w n) (not (accept l w n))))
(check-sat)
(pop 1)
; Queries 7 and 8. The sample gives 92.0%, not the pooled 90.4%.
(assert (and (= a1 800) (= b1 820) (= a2 940) (= b2 960)
             (= a3 1000) (= b3 (- 1))))
(push 1)
(assert (accept 920 184 3))
(check-sat)
(pop 1)
(assert (accept 904 181 3))
(check-sat)
