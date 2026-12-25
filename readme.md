Casio Calculator – Casio FX & School Math
Author: NDC Team
Version: 2027.1
Supported Languages: Bilingual Vietnamese & English (Auto-follow NVDA, Tiếng Việt, or independent English)
NVDA Compatibility: 2026.1.0 and later (tested up to NVDA 2027.1.0)
1. Overview
Casio Calculator (casio_fx) is an NVDA add-on that simulates the familiar MENU command layout of the Casio fx-580VN X scientific calculator, combined with comprehensive school mathematics tools covering arithmetic, algebra, geometry, calculus, and probability & statistics.
• Independent Bilingual Support & Live Language Switching: Every dialog, MENU command router, HTML report, and mathematical speech formatter supports both English and Vietnamese. You can let the add-on follow NVDA's language automatically or lock a dedicated add-on language and switch on the fly while working.
• Announces mathematical results in clear, structured natural-language speech (in your active add-on language) or switches instantly to standard international symbolic notation.
• Supports LaTeX and MathML input/output, structured math tree browsing, and interactive navigation with MathCAT.
• Provides memory registers (Ans, A, B, C, D, M), exact ↔ decimal toggling (S↔D), Degree/Radian angle switching, and persistent calculation history.
• Allows quick evaluation or direct loading of selected mathematical expressions from any document into the LaTeX calculator.
2. Installation & Math Library Setup
1. Install the .nvda-addon package via the NVDA Add-on Store or by opening the add-on file directly, then restart NVDA.
2. On first startup, the add-on checks for the symbolic math libraries mpmath and sympy (approximately 12 MB in total).
3. When prompted, choose Yes to automatically download the official pure-Python wheel packages from PyPI (pypi.org), verify their SHA-256 checksums locally, extract them into the add-on's lib/ folder, and restart NVDA.
4. You can also install or reinstall these libraries at any time from NVDA Settings → Casio Calculator, or by pressing I while the Casio command layer is active.
Security note: The add-on automatically disables itself on Windows secure screens (UAC prompts, logon screen) and does not write files or download libraries when NVDA is running as a temporary copy.
3. Global NVDA Shortcuts
Shortcut
Action
NVDA+Shift+C
Open the Casio FX Main Menu (also accessible via NVDA Menu → Tools → Casio FX Calculator...).
NVDA+Alt+C
Activate the Casio FX Command Layer (type MENU codes 0–9, A, H, press Left/Right Arrows to switch language, or use the quick keys below; press F1 for help, Backspace to go up one level, or Esc to exit).
Quick Keys Inside the NVDA+Alt+C Layer
• Left Arrow / Right Arrow: Quickly switch the add-on's display and math speech language (Tiếng Việt ↔ English) without opening Settings.
• M: Open the Casio FX Main Menu.
• L: Open the LaTeX & MathML calculator and load the currently selected formula (if any).
• S: Quickly calculate or solve the currently selected mathematical expression and speak the result.
• R: Speak all stored memory registers (Ans, A, B, C, D, and M).
• G: Toggle the angle unit between Degree and Radian.
• I: Download and install (or reinstall) the mpmath and sympy math libraries.
In addition, under NVDA's Input Gestures dialog (category Casio Calculator), you can assign custom gestures to unassigned commands: directly open Expression mode (MENU 1), open the LaTeX calculator with selection, quick-calculate selection, speak registers, toggle angle unit, open Calculation History (MENU H), and install/reinstall math libraries. Command descriptions in Input Gestures and the NVDA Tools menu item dynamically update to match the add-on's active language.
4. Casio FX MENU Command Reference
You can type the following codes directly after pressing NVDA+Alt+C, or after pressing F2 inside any Casio dialog. In the Main Menu, press Ctrl+F to search functions by English keywords, Vietnamese keywords (accented or unaccented), or MENU codes:
Code
Mode / Feature
0
LaTeX & MathML Calculator (evaluate, simplify, or solve real equations for x)
1
Expression Evaluation
2
Comprehensive Complex Number Analysis (real/imaginary parts, conjugate, modulus, argument)
3-1
Prime Factorization
3-6
Factorials (n!), Permutations (nPr), and Combinations (nCr)
4-1
1st & 2nd Derivatives and Derivative at a Point
4-2
Antiderivative and Definite Integral
4-6
Trigonometry Calculator
5-1
3D Vectors (Oxyz)
6-2
Statistics & Linear Regression y = ax + b (with correlation coefficient r)
7
School Mathematics Topics (26 curriculum topics across 5 groups: Arithmetic & Measurement, Algebra & Sequences, Geometry, Statistics & Probability, Calculus)
8
Function Value Table (TABLE, up to 45 rows with Min/Max summary)
9-1-2 / 9-1-3 / 9-1-4
Linear Systems with 2, 3, or 4 variables
9-2-2 / 9-2-3 / 9-2-4
Quadratic, Cubic, and Quartic Polynomial Equations
9-3
Arbitrary Equation Solver (SOLVE)
A-0 / A-2-1..4 / A-3-1..4 / A-4-1..4
Polynomial Inequalities of degree 2, 3, or 4 (>, <, >=, <=)
H
Calculation History & Memory Registers
5. In-Dialog Casio Function Keys
Key
Action
F1
Speak Casio shortcut help (or list sub-commands while in MENU/STO mode).
F2
Enter Casio MENU command mode inside the dialog (press F2 again or M to return to the Main Menu; press Left/Right Arrow right after F2 to hot-switch between Tiếng Việt ↔ English and refresh the open dialog live).
F3
Open the Casio Options (OPTN) menu: insert math snippets & variables (when focused in an input box), MathCAT interaction, math outline, copy options, STO, and Quick Language Switch.
F4 or Alt+G
Toggle angle unit between Degree and Radian.
Shift+F4
Toggle output format (structured natural-language speech in the active language ↔ standard symbolic format).
F5
Toggle between exact form and decimal approximation (S↔D).
F6
Factor the current integer result into prime factors (FACT).
F7
Store the current result into a memory register (STO, then press A, B, C, D, or M).
F8
Clear input fields (AC), reset filters in the Main Menu, or clear history in the History dialog.
Alt+M
Recall memory M (or Ans) into the currently focused input field.
Alt+I
Interact with the MathML expression using MathCAT.
Alt+T / Alt+D
Open the structured math outline tree of the result (Alt+T); in the LaTeX dialog, Alt+D opens the input formula outline.
Alt+B
Speak intermediate values (e.g., discriminant Δ, Viète sum/product, parabola vertex, cubic inflection point, determinant D, correlation coefficient r).
Alt+H / Alt+S
Preview the HTML/MathML report (or entered form problem) in NVDA Browse Mode with proper lang tagging (Alt+H), or export it to an HTML file (Alt+S).
Alt+C / Ctrl+Shift+C / Ctrl+Shift+T
Copy LaTeX code / copy MathML markup / copy plain result text to the clipboard.
Alt+R / Ctrl+Up, Ctrl+Down
Replay the spoken result (Alt+R); step through and read individual result lines in the Result dialog.
Ctrl+F / Ctrl+Enter
Bilingual quick-search in the Main Menu (Ctrl+F); run calculation in the LaTeX dialog (Ctrl+Enter).
Alt+Left / Esc
Return to Menu or edit the problem (Alt+Left); close the dialog or cancel an active LaTeX calculation (Esc).
6. Add-on Settings
Open NVDA Menu → Preferences → Settings → Casio Calculator to configure:
• Add-on display & math speech language: Choose Auto (follow NVDA) (default – selects Vietnamese when NVDA is set to Vietnamese and English otherwise), Tiếng Việt, or English. This custom language engine operates independently of NVDA's global interface language and applies immediately without restarting NVDA.
• Default angle unit: Degree or Radian.
• Result display format: Linear structured natural-language speech (Vietnamese / English) or standard international symbolic notation.
• Decimal rounding precision (S↔D): Configurable from 2 to 15 digits (default: 8). Changes take effect immediately.
• Key feedback beeps: Enable or disable short audio beeps when pressing Casio command keys.
• Math library management: View installation status for mpmath/sympy and trigger download or reinstallation.
Calculation history and memory registers are stored locally in casio_fx_state.json inside your NVDA configuration directory and are automatically removed when the add-on is uninstalled.
7. Highlights in Version 2027.1
• Comprehensive Bilingual Vietnamese – English Architecture (auto / vi / en): Added a dedicated add-on language selector (defaulting to Auto-follow NVDA) with instant live switching from Settings, via Left/Right Arrow in the NVDA+Alt+C / F2 command layer, or directly from the OPTN (F3) menu.
• Bilingual Math Speech & Live UI Refresh: Localized the entire MathSpeechFormatter, MathML outline explorer, LaTeX/MathML solver, all 18 scientific modes, all 26 school math topics & unit conversions, bilingual Ctrl+F search, dynamic Ans speech, and lang-tagged HTML reports for NVDA Browse Mode.
• Upgraded the Casio fx-580VN X MENU command system and layered keyboard router with full support for Ans, A–D, and M memory registers plus Degree/Radian switching.
• Synchronized the decimalPlaces configuration key and refined polynomial inequality solution set formatting as well as grouped-data statistics.
• Registered custom configuration sections via config.configSections and aligned compatibility for NVDA 2026.1 – 2026.3.x as well as NVDA 2027.1.
8. License, Copyright & Disclosures
1. Author Copyright & Open-Source License
Copyright (C) 2026 NDC Team.
This NVDA add-on is free and open-source software distributed under the terms of the GNU General Public License version 2, or (at your option) any later version (GPL-2.0-or-later). See the bundled COPYING.txt file or https://www.gnu.org/licenses/gpl-2.0.html for full license terms.
2. Third-Party Libraries & Network Usage
• Docutils tex2unichar.py (bundled at globalPlugins/casio_fx/engine/vendor/docmath/tex2unichar.py): LaTeX math to Unicode symbol translation tables originating from the Docutils project (generated by Günter Milde from the LUCR Math table), placed in the Public Domain.
• SymPy and mpmath: Licensed under the BSD 3-Clause License (Copyright (c) SymPy Development Team; Copyright (c) Fredrik Johansson and mpmath contributors). These libraries are not bundled inside the .nvda-addon package; only upon explicit user confirmation does the add-on download official pure-Python wheels from PyPI (pypi.org / files.pythonhosted.org) and verify their SHA-256 checksums locally.
• NVDA Core APIs & Bundled Runtime Components (wxPython, MathCAT): Used via NVDA's public add-on runtime under the GNU General Public License v2.0 or later. See THIRD_PARTY_NOTICES.md for full attributions.
3. AI Assistance Disclosure
Portions of the source code, refactoring, bilingual localization engineering, technical auditing, and documentation in this project were developed with the assistance of generative AI tools under the direct architectural design, bilingual Vietnamese – English mathematical speech specification, code review, and NVDA accessibility testing of the human authors. NDC Team retains full responsibility for the functionality, licensing compliance, and ongoing maintenance of this add-on.
4. Trademark Disclaimer
“CASIO” and “fx-580VN X” are trademarks or registered trademarks of Casio Computer Co., Ltd. This project is an independent, non-commercial accessibility add-on created for blind and visually impaired students and educators. It is not affiliated with, endorsed by, or sponsored by Casio Computer Co., Ltd. Product names and key layouts are referenced solely for descriptive and educational compatibility purposes.
