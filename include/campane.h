#pragma once

#ifndef PI
  #define PI 3.14159265358979323846f
#endif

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

static const ConfigCampana campane[] = {
    // [0] Campana piccola — riduzione 4:1, pendolo T=1.40 s
    {
        200.0f,                      // passiGiroMotore
        4.0f,                        // rapportoRiduzione
        1.5f * PI / 1.40f,           // omega0, inizialmente 2
        3.0f  * PI / 180.0f,         // aIniziale
        PI,                          // aMax
        0.5f  * PI / 180.0f,         // aMin
        70.0f * PI / 180.0f,         // aMaxDistesa
        165.0f * PI / 180.0f,        // aMinBicchiere
        12.0f * PI / 180.0f,         // angoloSpinta
        20.0f * PI / 180.0f,         // incrementoA (~10 attraversamenti fino a bicchiere)
        0.01f,                      // kSmorzamentoNaturale, prima era 0.015
        0.400f,                      // kSmorzamentoForzato (~15 semi-oscillazioni calata)
        500UL,                       // intervalloMinStepUs
        30.0f * PI / 180.0f,         // aTocco
        880                          // freqToccoHz (LA5)
    },
    // [1] Campana grande — riduzione 2:1, pendolo T=2.00 s
    {
        200.0f,                      // passiGiroMotore
        2.0f,                        // rapportoRiduzione
        2.0f * PI / 2.00f,           // omega0
        3.0f  * PI / 180.0f,         // aIniziale
        PI,                          // aMax
        0.5f  * PI / 180.0f,         // aMin
        70.0f * PI / 180.0f,         // aMaxDistesa
        165.0f * PI / 180.0f,        // aMinBicchiere
        12.0f * PI / 180.0f,         // angoloSpinta
        7.0f * PI / 180.0f,          // incrementoA (~25 attraversamenti fino a bicchiere)
        0.015f,                      // kSmorzamentoNaturale
        0.080f,                      // kSmorzamentoForzato (~56 semi-oscillazioni calata)
        500UL,                       // intervalloMinStepUs
        30.0f * PI / 180.0f,         // aTocco
        440                          // freqToccoHz (LA4)
    },
    // [2] Campana 3 — NEMA 23 3 Nm, riduzione 2:1, pendolo T~1.80 s
    {
        200.0f,                      // passiGiroMotore
        2.0f,                        // rapportoRiduzione (1:2)
        2.0f * PI / 1.80f,          // omega0
        3.0f  * PI / 180.0f,         // aIniziale
        PI,                          // aMax
        0.5f  * PI / 180.0f,         // aMin
        70.0f * PI / 180.0f,         // aMaxDistesa
        165.0f * PI / 180.0f,        // aMinBicchiere
        12.0f * PI / 180.0f,         // angoloSpinta
        10.0f * PI / 180.0f,         // incrementoA (~18 attraversamenti fino a bicchiere)
        0.015f,                      // kSmorzamentoNaturale
        0.100f,                      // kSmorzamentoForzato (~45 semi-oscillazioni calata)
        500UL,                       // intervalloMinStepUs
        30.0f * PI / 180.0f,         // aTocco
        523                          // freqToccoHz (DO5)
    },
    // [3] Campana 4 — NEMA 23 1.9 Nm, riduzione 2:1, pendolo T~1.60 s
    {
        200.0f,                      // passiGiroMotore
        2.0f,                        // rapportoRiduzione (1:2)
        2.0f * PI / 1.60f,          // omega0
        3.0f  * PI / 180.0f,         // aIniziale
        PI,                          // aMax
        0.5f  * PI / 180.0f,         // aMin
        70.0f * PI / 180.0f,         // aMaxDistesa
        165.0f * PI / 180.0f,        // aMinBicchiere
        12.0f * PI / 180.0f,         // angoloSpinta
        9.0f * PI / 180.0f,          // incrementoA (~20 attraversamenti fino a bicchiere)
        0.015f,                      // kSmorzamentoNaturale
        0.090f,                      // kSmorzamentoForzato (~50 semi-oscillazioni calata)
        500UL,                       // intervalloMinStepUs
        30.0f * PI / 180.0f,         // aTocco
        587                          // freqToccoHz (RE5)
    },
    // [4] Campana 5 — NEMA 17, riduzione 4:1, pendolo T~1.20 s
    {
        200.0f,                      // passiGiroMotore
        4.0f,                        // rapportoRiduzione (1:4)
        1.5f * PI / 1.20f,          // omega0
        3.0f  * PI / 180.0f,         // aIniziale
        PI,                          // aMax
        0.5f  * PI / 180.0f,         // aMin
        70.0f * PI / 180.0f,         // aMaxDistesa
        165.0f * PI / 180.0f,        // aMinBicchiere
        12.0f * PI / 180.0f,         // angoloSpinta
        18.0f * PI / 180.0f,         // incrementoA (~10 attraversamenti fino a bicchiere)
        0.01f,                       // kSmorzamentoNaturale
        0.350f,                      // kSmorzamentoForzato (~17 semi-oscillazioni calata)
        500UL,                       // intervalloMinStepUs
        30.0f * PI / 180.0f,         // aTocco
        784                          // freqToccoHz (SOL5)
    },
    // [5] Campana 6 — NEMA 17, riduzione 4:1, pendolo T~1.00 s
    {
        200.0f,                      // passiGiroMotore
        4.0f,                        // rapportoRiduzione (1:4)
        1.5f * PI / 1.00f,          // omega0
        3.0f  * PI / 180.0f,         // aIniziale
        PI,                          // aMax
        0.5f  * PI / 180.0f,         // aMin
        70.0f * PI / 180.0f,         // aMaxDistesa
        165.0f * PI / 180.0f,        // aMinBicchiere
        12.0f * PI / 180.0f,         // angoloSpinta
        22.0f * PI / 180.0f,         // incrementoA (~8 attraversamenti fino a bicchiere)
        0.01f,                       // kSmorzamentoNaturale
        0.450f,                      // kSmorzamentoForzato (~13 semi-oscillazioni calata)
        500UL,                       // intervalloMinStepUs
        30.0f * PI / 180.0f,         // aTocco
        988                          // freqToccoHz (SI5)
    }
};
