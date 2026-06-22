#include <Arduino.h>
#include <unity.h>
#include "motore_stepper.h"
#include <math.h>

static const float PI_F = 3.14159265f;

// ----------------------------------------------------------------------------
// omegaDaAmpiezza
// ----------------------------------------------------------------------------

void test_omega_piccolo_angolo_vicino_a_omega0(void) {
    // A piccola ampiezza la correzione e' trascurabile: omega ≈ omega0
    float omega0 = 2.0f * PI_F / 1.40f;
    float omega  = omegaDaAmpiezza(omega0, 0.01f);
    TEST_ASSERT_FLOAT_WITHIN(0.001f, omega0, omega);
}

void test_omega_grande_angolo_minore_di_omega0(void) {
    // A grande ampiezza il pendolo e' piu' lento: omega < omega0
    float omega0 = 2.0f * PI_F / 1.40f;
    float omega  = omegaDaAmpiezza(omega0, 80.0f * PI_F / 180.0f);
    TEST_ASSERT_TRUE(omega < omega0);
}

void test_omega_formula_numerica(void) {
    // Verifica ω/ω₀ = AGM(1, cos(A/2)) contro valori di riferimento esatti.
    // Derivati dall'identità K(sin(A/2)) = π/(2·AGM(1,cos(A/2))).
    float omega0 = 1.0f;
    // A = 60°: AGM(1, cos(30°)) = AGM(1, 0.86603) ≈ 0.93180
    TEST_ASSERT_FLOAT_WITHIN(0.0001f, 0.93180f, omegaDaAmpiezza(omega0, PI_F / 3.0f));
    // A = 150°: AGM(1, cos(75°)) = AGM(1, 0.25882) ≈ 0.56737
    // (la serie di Lindstedt al 4° ordine darebbe 0.587: errore > 3%)
    TEST_ASSERT_FLOAT_WITHIN(0.0001f, 0.56737f, omegaDaAmpiezza(omega0, 5.0f * PI_F / 6.0f));
}

// ----------------------------------------------------------------------------
// trattoPercorsoNellaZonaSpinta
// ----------------------------------------------------------------------------

void test_tratto_entrambi_dentro(void) {
    // Da 0.05 a 0.10 dentro la zona ±0.20 → tratto = 0.05
    float t = trattoPercorsoNellaZonaSpinta(0.05f, 0.10f, 0.20f);
    TEST_ASSERT_FLOAT_WITHIN(0.0001f, 0.05f, t);
}

void test_tratto_entrambi_fuori_stesso_lato(void) {
    // Entrambi oltre il limite positivo → nessun contributo
    float t = trattoPercorsoNellaZonaSpinta(0.25f, 0.30f, 0.20f);
    TEST_ASSERT_FLOAT_WITHIN(0.0001f, 0.0f, t);
}

void test_tratto_entrambi_fuori_lato_negativo(void) {
    float t = trattoPercorsoNellaZonaSpinta(-0.30f, -0.25f, 0.20f);
    TEST_ASSERT_FLOAT_WITHIN(0.0001f, 0.0f, t);
}

void test_tratto_ingresso_nella_zona(void) {
    // theta1 fuori (-0.30), theta2 dentro (-0.10): percorso = 0.20-0.10 = 0.10
    float t = trattoPercorsoNellaZonaSpinta(-0.30f, -0.10f, 0.20f);
    TEST_ASSERT_FLOAT_WITHIN(0.0001f, 0.10f, t);
}

void test_tratto_uscita_dalla_zona(void) {
    // theta1 dentro (0.10), theta2 fuori (0.30): percorso = 0.20-0.10 = 0.10
    float t = trattoPercorsoNellaZonaSpinta(0.10f, 0.30f, 0.20f);
    TEST_ASSERT_FLOAT_WITHIN(0.0001f, 0.10f, t);
}

void test_tratto_attraversamento_completo(void) {
    // Da -limite a +limite: percorso = 2*limite
    float lim = 0.20f;
    float t = trattoPercorsoNellaZonaSpinta(-lim, lim, lim);
    TEST_ASSERT_FLOAT_WITHIN(0.0001f, 2.0f * lim, t);
}

// ----------------------------------------------------------------------------
// constrainFloat
// ----------------------------------------------------------------------------

void test_constrain_dentro_range(void) {
    TEST_ASSERT_FLOAT_WITHIN(0.0001f, 5.0f, constrainFloat(5.0f, 1.0f, 10.0f));
}

void test_constrain_sotto_minimo(void) {
    TEST_ASSERT_FLOAT_WITHIN(0.0001f, 1.0f, constrainFloat(0.5f, 1.0f, 10.0f));
}

void test_constrain_sopra_massimo(void) {
    TEST_ASSERT_FLOAT_WITHIN(0.0001f, 10.0f, constrainFloat(15.0f, 1.0f, 10.0f));
}

void test_constrain_sul_limite(void) {
    TEST_ASSERT_FLOAT_WITHIN(0.0001f, 1.0f,  constrainFloat(1.0f,  1.0f, 10.0f));
    TEST_ASSERT_FLOAT_WITHIN(0.0001f, 10.0f, constrainFloat(10.0f, 1.0f, 10.0f));
}

// ----------------------------------------------------------------------------
// Runner
// ----------------------------------------------------------------------------

void setup() {
    delay(2000);
    UNITY_BEGIN();

    RUN_TEST(test_omega_piccolo_angolo_vicino_a_omega0);
    RUN_TEST(test_omega_grande_angolo_minore_di_omega0);
    RUN_TEST(test_omega_formula_numerica);

    RUN_TEST(test_tratto_entrambi_dentro);
    RUN_TEST(test_tratto_entrambi_fuori_stesso_lato);
    RUN_TEST(test_tratto_entrambi_fuori_lato_negativo);
    RUN_TEST(test_tratto_ingresso_nella_zona);
    RUN_TEST(test_tratto_uscita_dalla_zona);
    RUN_TEST(test_tratto_attraversamento_completo);

    RUN_TEST(test_constrain_dentro_range);
    RUN_TEST(test_constrain_sotto_minimo);
    RUN_TEST(test_constrain_sopra_massimo);
    RUN_TEST(test_constrain_sul_limite);

    UNITY_END();
}

void loop() {}
