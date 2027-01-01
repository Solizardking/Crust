/* Scalar System V AMD64 implementation of checked_debit, six argument orders. */
.text

.macro FUNCTION name, cmp_rhs, cmp_lhs, sub_rhs, sub_lhs, eq_rhs, eq_lhs
.globl \name
.type \name, @function
\name:
    xorl %eax, %eax
    cmpq \cmp_rhs, \cmp_lhs
    jb .L\name\()_done
    subq \sub_rhs, \sub_lhs
    cmpq \eq_rhs, \eq_lhs
    sete %al
.L\name\()_done:
    ret
.size \name, .-\name
.endm

/* Signature order codes: b=balance, a=amount, e=expected. */
FUNCTION checked_debit_bae, %rsi, %rdi, %rsi, %rdi, %rdx, %rdi
FUNCTION checked_debit_bea, %rdx, %rdi, %rdx, %rdi, %rsi, %rdi
FUNCTION checked_debit_abe, %rdi, %rsi, %rdi, %rsi, %rdx, %rsi
FUNCTION checked_debit_aeb, %rdi, %rdx, %rdi, %rdx, %rsi, %rdx
FUNCTION checked_debit_eba, %rdx, %rsi, %rdx, %rsi, %rdi, %rsi
FUNCTION checked_debit_eab, %rsi, %rdx, %rsi, %rdx, %rdi, %rdx

.section .note.GNU-stack,"",@progbits
