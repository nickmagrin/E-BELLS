#pragma once
#include <Arduino.h>

struct ConfigCampana {
    float         passiGiroMotore;
    float         rapportoRiduzione;
    float         omega0;
    float         aIniziale;
    float         aMax;
    float         aMin;
    float         aMaxDistesa;
    float         aMinBicchiere;
    float         angoloSpinta;
    float         incrementoA;
    float         kSmorzamentoNaturale;
    float         kSmorzamentoForzato;
    unsigned long intervalloMinStepUs;
    float         aTocco;
    unsigned int  freqToccoHz;
};

static const ConfigCampana campane_default[] = {
    // [0] Campana 1 — Motore: NEMA 23, pendolo T=2.30 s
    {
        200.0f,                      // passiGiroMotore (NEMA 23)
        2.0f,                        // rapportoRiduzione
        2.0f * PI / 2.30f,           // omega0
        3.0f  * PI / 180.0f,         // aIniziale
        PI,                          // aMax
        0.5f  * PI / 180.0f,         // aMin
        135.0f * PI / 180.0f,         // aMaxDistesa
        167.0f * PI / 180.0f,        // aMinBicchiere
        12.0f * PI / 180.0f,         // angoloSpinta
        8.20f * PI / 180.0f,          // incrementoA (~20 rintocchi salita)
        0.015f,                      // kSmorzamentoNaturale
        0.025f,                      // kSmorzamentoForzato (~200 rintocchi calata)
        500UL,                       // intervalloMinStepUs
        30.0f * PI / 180.0f,         // aTocco
        233                          // freqToccoHz
    },
    // [1] Campana 2 — Motore: NEMA 17, pendolo T=2.20 s
    {
        200.0f,                      // passiGiroMotore (NEMA 17)
        2.0f,                        // rapportoRiduzione
        2.0f * PI / 2.20f,           // omega0
        3.0f  * PI / 180.0f,         // aIniziale
        PI,                          // aMax
        0.5f  * PI / 180.0f,         // aMin
        135.0f * PI / 180.0f,         // aMaxDistesa
        167.0f * PI / 180.0f,        // aMinBicchiere
        12.0f * PI / 180.0f,         // angoloSpinta
        8.20f * PI / 180.0f,          // incrementoA (~20 rintocchi salita)
        0.015f,                      // kSmorzamentoNaturale
        0.028f,                      // kSmorzamentoForzato (~190 rintocchi calata)
        500UL,                       // intervalloMinStepUs
        30.0f * PI / 180.0f,         // aTocco
        261                          // freqToccoHz
    },
    // [2] Campana 3 — Motore: NEMA 23, pendolo T=2.10 s
    {
        200.0f,                      // passiGiroMotore (NEMA 23)
        2.0f,                        // rapportoRiduzione
        2.0f * PI / 2.10f,           // omega0
        3.0f  * PI / 180.0f,         // aIniziale
        PI,                          // aMax
        0.5f  * PI / 180.0f,         // aMin
        135.0f * PI / 180.0f,         // aMaxDistesa
        165.0f * PI / 180.0f,        // aMinBicchiere
        12.0f * PI / 180.0f,         // angoloSpinta
        8.10f * PI / 180.0f,          // incrementoA (~20 rintocchi salita)
        0.015f,                      // kSmorzamentoNaturale
        0.046f,                      // kSmorzamentoForzato (~120 rintocchi calata)
        500UL,                       // intervalloMinStepUs
        30.0f * PI / 180.0f,         // aTocco
        293                          // freqToccoHz
    },
    // [3] Campana 4 — Motore: NEMA 23, pendolo T=1.50 s
    {
        200.0f,                      // passiGiroMotore (NEMA 23)
        4.0f,                        // rapportoRiduzione
        1.5f * PI / 1.50f,           // omega0
        3.0f  * PI / 180.0f,         // aIniziale
        PI,                          // aMax
        0.5f  * PI / 180.0f,         // aMin
        135.0f * PI / 180.0f,         // aMaxDistesa
        167.0f * PI / 180.0f,        // aMinBicchiere
        12.0f * PI / 180.0f,         // angoloSpinta
        9.11f * PI / 180.0f,          // incrementoA (~18 rintocchi salita)
        0.010f,                      // kSmorzamentoNaturale
        0.043f,                      // kSmorzamentoForzato (~179 rintocchi calata)
        500UL,                       // intervalloMinStepUs
        30.0f * PI / 180.0f,         // aTocco
        311                          // freqToccoHz
    },
    // [4] Campana 5 — Motore: NEMA 17, pendolo T=1.40 s
    {
        200.0f,                      // passiGiroMotore (NEMA 17)
        4.0f,                        // rapportoRiduzione
        1.5f * PI / 1.40f,           // omega0
        3.0f  * PI / 180.0f,         // aIniziale
        PI,                          // aMax
        0.5f  * PI / 180.0f,         // aMin
        135.0f * PI / 180.0f,         // aMaxDistesa
        169.0f * PI / 180.0f,        // aMinBicchiere
        12.0f * PI / 180.0f,         // angoloSpinta
        11.86f * PI / 180.0f,          // incrementoA (~14 rintocchi salita)
        0.010f,                      // kSmorzamentoNaturale
        0.067f,                      // kSmorzamentoForzato (~123 rintocchi calata)
        500UL,                       // intervalloMinStepUs
        30.0f * PI / 180.0f,         // aTocco
        349                          // freqToccoHz
    },
    // [5] Campana 6 — Motore: NEMA 17, pendolo T=1.30 s
    {
        200.0f,                      // passiGiroMotore (NEMA 17)
        4.0f,                        // rapportoRiduzione
        1.5f * PI / 1.30f,           // omega0
        3.0f  * PI / 180.0f,         // aIniziale
        PI,                          // aMax
        0.5f  * PI / 180.0f,         // aMin
        135.0f * PI / 180.0f,         // aMaxDistesa
        167.0f * PI / 180.0f,        // aMinBicchiere
        12.0f * PI / 180.0f,         // angoloSpinta
        13.67f * PI / 180.0f,          // incrementoA (~12 rintocchi salita)
        0.010f,                      // kSmorzamentoNaturale
        0.074f,                      // kSmorzamentoForzato (~120 rintocchi calata)
        500UL,                       // intervalloMinStepUs
        30.0f * PI / 180.0f,         // aTocco
        392                          // freqToccoHz
    }
};
