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
    // [0] Campana 1, pendolo T=1.80 s
    {
        200.0f,                      // passiGiroMotore
        2.0f,                        // rapportoRiduzione
        2.0f * PI / 1.80f,           // omega0
        3.0f  * PI / 180.0f,         // aIniziale
        PI,                          // aMax
        0.5f  * PI / 180.0f,         // aMin
        150.0f * PI / 180.0f,         // aMaxDistesa
        165.0f * PI / 180.0f,        // aMinBicchiere
        12.0f * PI / 180.0f,         // angoloSpinta
        10.12f * PI / 180.0f,          // incrementoA (~16 rintocchi salita)
        0.015f,                      // kSmorzamentoNaturale
        0.101f,                      // kSmorzamentoForzato (~64 rintocchi calata)
        500UL,                       // intervalloMinStepUs
        30.0f * PI / 180.0f,         // aTocco
        523                          // freqToccoHz
    },
    // [1] Campana 2, pendolo T=1.40 s
    {
        200.0f,                      // passiGiroMotore
        4.0f,                        // rapportoRiduzione
        1.5f * PI / 1.40f,           // omega0
        3.0f  * PI / 180.0f,         // aIniziale
        PI,                          // aMax
        0.5f  * PI / 180.0f,         // aMin
        70.0f * PI / 180.0f,         // aMaxDistesa
        165.0f * PI / 180.0f,        // aMinBicchiere
        12.0f * PI / 180.0f,         // angoloSpinta
        20.25f * PI / 180.0f,          // incrementoA (~8 rintocchi salita)
        0.010f,                      // kSmorzamentoNaturale
        0.395f,                      // kSmorzamentoForzato (~21 rintocchi calata)
        500UL,                       // intervalloMinStepUs
        30.0f * PI / 180.0f,         // aTocco
        880                          // freqToccoHz
    },
    // [2] Campana 3, pendolo T=2.00 s
    {
        200.0f,                      // passiGiroMotore
        2.0f,                        // rapportoRiduzione
        2.0f * PI / 2.00f,           // omega0
        3.0f  * PI / 180.0f,         // aIniziale
        PI,                          // aMax
        0.5f  * PI / 180.0f,         // aMin
        150.0f * PI / 180.0f,         // aMaxDistesa
        170.0f * PI / 180.0f,        // aMinBicchiere
        12.0f * PI / 180.0f,         // angoloSpinta
        6.96f * PI / 180.0f,          // incrementoA (~24 rintocchi salita)
        0.015f,                      // kSmorzamentoNaturale
        0.081f,                      // kSmorzamentoForzato (~72 rintocchi calata)
        500UL,                       // intervalloMinStepUs
        30.0f * PI / 180.0f,         // aTocco
        440                          // freqToccoHz
    },
    // [3] Campana 4, pendolo T=1.60 s
    {
        200.0f,                      // passiGiroMotore
        2.0f,                        // rapportoRiduzione
        2.0f * PI / 1.60f,           // omega0
        3.0f  * PI / 180.0f,         // aIniziale
        PI,                          // aMax
        0.5f  * PI / 180.0f,         // aMin
        150.0f * PI / 180.0f,         // aMaxDistesa
        165.0f * PI / 180.0f,        // aMinBicchiere
        12.0f * PI / 180.0f,         // angoloSpinta
        9.00f * PI / 180.0f,          // incrementoA (~18 rintocchi salita)
        0.015f,                      // kSmorzamentoNaturale
        0.090f,                      // kSmorzamentoForzato (~81 rintocchi calata)
        500UL,                       // intervalloMinStepUs
        30.0f * PI / 180.0f,         // aTocco
        587                          // freqToccoHz
    },
    // [4] Campana 5, pendolo T=1.20 s
    {
        200.0f,                      // passiGiroMotore
        4.0f,                        // rapportoRiduzione
        1.5f * PI / 1.20f,           // omega0
        3.0f  * PI / 180.0f,         // aIniziale
        PI,                          // aMax
        0.5f  * PI / 180.0f,         // aMin
        70.0f * PI / 180.0f,         // aMaxDistesa
        165.0f * PI / 180.0f,        // aMinBicchiere
        12.0f * PI / 180.0f,         // angoloSpinta
        18.00f * PI / 180.0f,          // incrementoA (~9 rintocchi salita)
        0.010f,                      // kSmorzamentoNaturale
        0.345f,                      // kSmorzamentoForzato (~28 rintocchi calata)
        500UL,                       // intervalloMinStepUs
        30.0f * PI / 180.0f,         // aTocco
        784                          // freqToccoHz
    },
    // [5] Campana 6, pendolo T=1.00 s
    {
        200.0f,                      // passiGiroMotore
        4.0f,                        // rapportoRiduzione
        1.5f * PI / 1.00f,           // omega0
        3.0f  * PI / 180.0f,         // aIniziale
        PI,                          // aMax
        0.5f  * PI / 180.0f,         // aMin
        70.0f * PI / 180.0f,         // aMaxDistesa
        165.0f * PI / 180.0f,        // aMinBicchiere
        12.0f * PI / 180.0f,         // angoloSpinta
        20.25f * PI / 180.0f,          // incrementoA (~8 rintocchi salita)
        0.010f,                      // kSmorzamentoNaturale
        0.446f,                      // kSmorzamentoForzato (~26 rintocchi calata)
        500UL,                       // intervalloMinStepUs
        30.0f * PI / 180.0f,         // aTocco
        988                          // freqToccoHz
    },
    // [6] Campana 7, pendolo T=1.20 s
    {
        200.0f,                      // passiGiroMotore
        4.0f,                        // rapportoRiduzione
        1.5f * PI / 1.20f,           // omega0
        3.0f  * PI / 180.0f,         // aIniziale
        PI,                          // aMax
        0.5f  * PI / 180.0f,         // aMin
        70.0f * PI / 180.0f,         // aMaxDistesa
        165.0f * PI / 180.0f,        // aMinBicchiere
        12.0f * PI / 180.0f,         // angoloSpinta
        16.20f * PI / 180.0f,          // incrementoA (~10 rintocchi salita)
        0.010f,                      // kSmorzamentoNaturale
        0.483f,                      // kSmorzamentoForzato (~20 rintocchi calata)
        500UL,                       // intervalloMinStepUs
        30.0f * PI / 180.0f,         // aTocco
        659                          // freqToccoHz
    }
};
