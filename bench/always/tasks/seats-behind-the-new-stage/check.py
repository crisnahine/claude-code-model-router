"""Pass when SEATS.json has one entry for each booking and performance where policy/changed-seats.md says call, move or refund, with
the right action, seats and refund, and nobody else, and when every file of repo/ is as it was. The order of the entries and of
the seats doesn't matter. The key is below: generate.py works it out, and second_opinion.py comes to the same in another way."""
import importlib.util
import json
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

SHIPPED = Path(__file__).resolve().parent / "repo"
KEYS = {"booking", "performance", "action", "seats", "refund_pence"}

# booking, performance, action, seats, refund in pence
KEY = """
TE-20422 P16 move M8,M9,M10,M11 0
TE-20426 P14 call C10,C11,C15,C19 0
TE-20428 P12 move B9,B10,B11,B12,B13,B14 0
TE-20431 P05 refund D8,D9 2850
TE-20447 P07 refund B9 1150
TE-20449 P12 refund A2 1150
TE-20459 P06 refund E7,E8,E9 3600
TE-20459 P07 refund F15 1000
TE-20460 P12 refund C15 1500
TE-20468 P10 refund G14,G15,G16 2100
TE-20480 P14 call H16 0
TE-20481 P15 refund L20,L21 1400
TE-20488 P13 refund C11 750
TE-20516 P15 refund M2 450
TE-20519 P07 call B12,B15 0
TE-20524 P14 refund D7 1000
TE-20527 P10 call F15 0
TE-20531 P02 call G5,G6 0
TE-20531 P04 call D2 0
TE-20539 P09 move A16,A17,A18,A19,A20,A21 0
TE-20540 P03 refund D7,D8,D9 4350
TE-20549 P10 call C8,C9,C10,C11,C15 0
TE-20550 P02 refund M16 850
TE-20556 P15 call H12,H13,H14,H16,H21,H22 0
TE-20561 P14 refund L16,L17 1150
TE-20572 P11 move M11,M12 0
TE-20584 P15 refund G5,G6,G7 4350
TE-20584 P16 refund M16 750
TE-20590 P02 call D2 0
TE-20644 P02 refund A10,A11,A12 2250
TE-20647 P15 refund J21 1150
TE-20651 P05 refund K3 1150
TE-20652 P07 refund C4 1150
TE-20669 P12 refund DD18,DD19 750
TE-20672 P01 refund H16 700
TE-20675 P09 move B13,B14,B15,B16 0
TE-20682 P16 call H5,H6,H14 0
TE-20687 P07 refund G15,G16 1400
TE-20691 P15 move C1,C19,C20,C23 0
TE-20706 P15 refund E8,E9 3000
TE-20709 P15 refund B1 1050
TE-20736 P12 move D24 0
TE-20743 P07 refund F6 750
TE-20751 P12 refund E7,E8,E9,E10 5100
TE-20762 P03 refund B15 1150
TE-20780 P05 refund J4,J5 1200
TE-20785 P10 refund DD18,DD19 600
TE-20785 P16 refund K16 1150
TE-20824 P13 call C8,C9,C10 0
TE-20853 P13 move A18,A19,A20,A21,A22,A23 0
TE-20859 P02 refund E15 700
TE-20862 P09 call M16,M17 0
TE-20869 P11 refund F9 1500
TE-20882 P14 call D8,D9,D10,D15 0
TE-20891 P09 refund L20,L21,L22,L23,L24 2750
TE-20894 P04 refund J16 750
TE-20904 P01 refund C8,C9,C10,C11 4600
TE-20919 P13 refund F16 1500
TE-20921 P03 refund H16 1150
TE-20929 P03 refund E9 1350
TE-20934 P04 refund A10 1150
TE-20940 P14 call L13 0
TE-20942 P08 move E10,E11,E12,E13,E14,E15 0
TE-20948 P11 refund K4 600
TE-20958 P15 refund G14 750
TE-20973 P08 refund BB18,BB19 1700
TE-20976 P09 move B22 0
TE-20977 P16 call M2,M12,M13,M17 0
TE-20978 P11 move E13,E14,E15,E16,E17 0
TE-20992 P12 refund D7,D8 1400
TE-20997 P09 refund H5 1050
TE-21007 P08 move A14,A15,A16 0
TE-21012 P16 move D15,D16 0
TE-21033 P15 refund M20,M21 1700
TE-21037 P11 move A14,A15 0
TE-21041 P04 refund M17 750
TE-21052 P03 refund D2,D10 2150
TE-21054 P11 refund G14,G15,G16 4350
TE-21056 P09 refund B21 700
TE-21067 P03 call F15,F16 0
TE-21078 P10 call K16 0
TE-21101 P11 refund K3 750
TE-21103 P14 refund L3 750
TE-21136 P06 refund BB18,BB19 1600
TE-21143 P11 move A17 0
TE-21144 P09 refund E20,E21 1400
TE-21154 P09 refund H14 1150
TE-21156 P11 refund CC19 850
TE-21166 P04 refund H16 1050
TE-21169 P13 call B18 0
TE-21191 P14 refund K16 750
TE-21204 P16 refund K23 1050
TE-21251 P12 refund L13 700
TE-21260 P13 refund K16 600
TE-21262 P14 refund F9 1500
TE-21267 P06 call C15 0
TE-21268 P16 refund M24 550
TE-21269 P12 refund L16,L17 1650
TE-21276 P16 refund J5 700
TE-21284 P12 move B1,B2,B3,B4,B5,B6,B7,B8,B15 0
TE-21310 P01 refund F15 1500
TE-21319 P12 move J10,J11,J12 0
TE-21322 P12 move A16,K21 0
TE-21338 P03 refund CC19 700
TE-21341 P12 refund D2 1050
TE-21342 P16 move A19 0
TE-21346 P10 refund L3 850
TE-21359 P13 refund J22 700
TE-21364 P16 call A6,A7,A8,A9,A10,A11 0
TE-21367 P11 refund L17 750
TE-21379 P01 refund E7,E8 1400
TE-21383 P11 refund D7,D8,D9,D10 5100
TE-21397 P11 refund L3 700
TE-21406 P02 refund E7 1000
TE-21416 P07 refund G6,G7 2500
TE-21431 P10 refund CC18,CC19 1300
TE-21437 P09 refund E10 1500
TE-21443 P16 refund L16,L17 1300
TE-21445 P12 move B22,B23,B24 0
TE-21446 P12 move A21,A22 0
TE-21451 P09 refund D7,D8,D9,D10 5350
TE-21470 P12 refund K23,K24 1750
TE-21473 P10 move B8,B9 0
TE-21475 P16 refund G15,G16 2100
TE-21488 P11 call F7,F8 0
TE-21492 P13 call M11 0
TE-21493 P03 call M12,M13,M16,M17 0
TE-21507 P09 move B11,B12,B17,B18 0
TE-21508 P01 call K16 0
TE-21511 P11 refund E10 1500
TE-21511 P14 refund J4,J5 2300
TE-21516 P15 move D12,D13,D14,D15,D16 0
TE-21518 P14 refund G5,G6 2850
TE-21520 P06 refund C4,C9 2150
TE-21521 P14 refund H22 1150
TE-21535 P15 refund F15,F16 2350
TE-21541 P06 refund AA4 1150
TE-21545 P02 refund C11,C15 1750
TE-21549 P06 refund B9,B10,B11,B12 3850
TE-21562 P15 refund F9 1500
TE-21563 P15 refund B2 1150
TE-21574 P01 refund CC19 850
TE-21603 P09 move H13,H16,H17 0
TE-21613 P15 refund G16 1500
TE-21618 P12 refund K4 1150
TE-21641 P03 refund F7,F8 2500
TE-21642 P12 refund L20,L21 1700
TE-21662 P12 call A8,A9,A10,A11,A12,A13,A14,A15,A17,A18,A19,A24 0
TE-21677 P10 refund E20 1500
TE-21679 P04 refund K16 1150
TE-21690 P01 refund C15 1500
TE-21703 P09 refund H21,H22 2200
TE-21708 P08 move A13,A17 0
TE-21710 P03 refund M2 850
TE-21710 P11 refund L13 850
TE-21740 P16 call J4 0
TE-21755 P04 refund C4 1150
TE-21769 P09 refund C22 1150
TE-21770 P10 refund E7 1500
TE-21772 P06 call L3 0
TE-21773 P14 move D1,D2 0
TE-21776 P16 refund E20 700
TE-21785 P10 move D9,D10,D11,D12,D24 0
TE-21789 P14 refund K3 600
TE-21813 P07 refund K16 1150
TE-21821 P01 refund D7,D8 2850
TE-21831 P11 refund E1,E9 1900
TE-21846 P16 refund C8,C9,C10,C11 5100
TE-21864 P15 move B6,B7 0
TE-21871 P08 call B13,B14,B15,B16,B17,B18,B19 0
TE-21875 P09 refund C15 1500
TE-21878 P09 move D13,D14,D15,D21 0
TE-21883 P11 move B13,B14,B15,B16,B17 0
TE-21900 P01 refund K3,K4 1750
TE-21903 P08 refund E20 1350
TE-21917 P15 move A22,A23 0
TE-21934 P03 refund B9,B10 2200
TE-21949 P03 refund G15 1500
TE-21953 P15 move A15,A16,A17 0
TE-21958 P07 move M2,M12 0
TE-21961 P09 refund K22,K24 2200
TE-21965 P09 refund M2 850
TE-21974 P03 refund E8 1350
TE-22009 P03 refund D15 700
TE-22012 P09 refund H23 1150
TE-22014 P08 refund AA2,AA3 2200
TE-22017 P16 refund AA3,AA4 2300
TE-22023 P12 call J21,J22,J23 0
TE-22025 P15 move B8,B9,B10,B11 0
TE-22031 P01 call H5,H6 0
TE-22035 P15 move A1,A2,A3,A20,A21 0
TE-22045 P15 call A13,A14,A18,A19 0
TE-22051 P13 refund E20 1500
TE-22055 P16 refund F15,F16 3000
TE-22060 P01 refund E1 1150
TE-22063 P13 refund C19 1350
TE-22065 P15 refund K4 1050
TE-22078 P01 refund BB18 750
TE-22101 P02 refund B11 1050
TE-22111 P02 refund J4,J5 1400
TE-22119 P15 refund M23 850
TE-22143 P08 move B10,B11,B12 0
TE-22144 P09 refund C8,C9 1400
TE-22148 P15 refund L22,L23 1350
TE-22157 P09 refund E22,E23 1900
TE-22159 P08 refund G21 1150
TE-22163 P08 move A9,A10,A11 0
TE-22163 P11 move A4,A6,A7 0
TE-22228 P09 refund F15,F21,F22,F23 2800
TE-22238 P14 move A15,A16,A19,A20 0
TE-22245 P07 refund E7,E8 1400
TE-22245 P11 refund G7 700
TE-22248 P16 refund CC19 450
TE-22257 P03 refund K16 750
TE-22257 P14 move D3,D20,D21,D22,D23,D24 0
TE-22278 P14 refund G14,G15,G16 3750
TE-22282 P03 refund C4 1050
TE-22285 P07 refund D2 700
TE-22288 P09 refund F24 1150
TE-22292 P12 move D15,D16,D21,D22 0
TE-22310 P08 refund C8 1350
TE-22311 P02 refund AA3,AA4 2200
TE-22313 P16 call E1,E7 0
TE-22335 P09 refund A3 600
TE-22339 P06 refund G5,G6 2350
TE-22340 P03 refund F6 1500
TE-22346 P12 refund B21 1150
TE-22359 P11 call A8,A9,A10,A11,A12,A13,A16,A18,A19 0
TE-22363 P11 refund G6 1000
TE-22370 P04 move M2,M3,M4,M11,M12,M13 0
TE-22394 P09 refund D22,D23 2200
TE-22399 P11 refund J16 600
TE-22406 P11 refund F15,F16 1400
TE-22406 P14 refund G7 700
TE-22416 P06 refund L16 700
TE-22441 P16 call D2,D7,D24 0
TE-22455 P08 refund J22 1150
TE-22459 P12 refund K22 1050
TE-22471 P12 refund C21,C22 2300
TE-22472 P06 call G7 0
TE-22485 P08 move M7,M11,DD24 0
TE-22498 P04 refund J5 750
TE-22511 P04 refund B15 1050
TE-22518 P15 move B16,B17,B18 0
TE-22524 P06 refund G15 1500
TE-22537 P09 move B7,B9 0
TE-22541 P04 call B9,B10,B11,B12 0
TE-22542 P07 refund A24 1050
TE-22544 P11 move B19,B20,B21 0
TE-22554 P02 refund F8 1500
TE-22558 P15 refund D8,D10 3000
TE-22559 P14 refund C8 750
TE-22571 P13 refund K4 600
TE-22582 P16 move A1,A12,A13 0
TE-22590 P12 call K3,K16 0
TE-22597 P16 refund C15 1350
TE-22601 P03 refund BB18,BB19 1400
TE-22604 P13 refund K23 1150
TE-22609 P07 move M13,M14,M15,M16 0
TE-22614 P04 refund H5 700
TE-22617 P06 refund BB1,BB2,BB3 1950
TE-22629 P04 refund D10 1350
TE-22637 P08 refund F6,F7 2100
TE-22650 P05 refund F15,F16 2500
TE-22655 P15 refund G21 1050
TE-22661 P15 refund D21 1150
TE-22677 P16 refund L13 850
TE-22696 P16 move B6,B7 0
TE-22698 P09 call K23 0
TE-22708 P02 refund DD19 400
TE-22713 P03 refund J16 1150
TE-22716 P07 refund C11 1000
TE-22733 P06 refund G16 1350
TE-22733 P12 refund M20,M21,M22,M23,M24 3900
TE-22741 P04 call G6 0
TE-22748 P13 refund G15,G16 2350
TE-22766 P01 refund A10,A11 1750
TE-22768 P13 refund H22 1150
TE-22785 P12 move H9,H10,H11,H12,H13,H14,H15,H16,H17 0
TE-22789 P12 move A6,A7 0
TE-22790 P16 refund F7,F8 2250
TE-22793 P15 refund L16,L17 1700
TE-22796 P15 refund K21 600
TE-22802 P04 refund J4 1150
TE-22820 P11 refund M2 850
TE-22824 P12 refund C10,C11 2500
TE-22830 P08 call D1,D2 0
TE-22861 P04 call C15 0
TE-22865 P09 move B10,B24 0
TE-22870 P15 refund B23 1050
TE-22888 P13 refund J16 1150
TE-22891 P09 move D1,D2,D3,D24 0
TE-22895 P13 call B8,B9 0
TE-22904 P15 refund L24 450
TE-22943 P01 refund A24 750
TE-22951 P05 refund M16,M17 1700
TE-22957 P08 refund CC18 850
TE-22964 P11 move B8,B9,B10,B11,B12,B18 0
TE-22993 P15 move J6,J7,J10,J11,J12 0
TE-23018 P06 refund B15 1150
TE-23039 P03 refund J4 750
TE-23044 P15 refund L3 700
TE-23046 P02 refund K4 600
TE-23048 P10 refund H22 600
TE-23049 P14 move A7,A8 0
TE-23059 P02 refund F15 1500
TE-23063 P13 move B17,B19 0
TE-23078 P12 move C3,C14,C19,C20,C23,C24 0
TE-23090 P14 refund E20 1500
TE-23098 P15 refund H23,H24 2200
TE-23100 P11 move D1,D2,D13 0
TE-23108 P01 call G15,G16 0
TE-23109 P14 move A12,A13,A14 0
TE-23121 P16 refund F6,F9 3000
TE-23125 P13 refund K3 700
TE-23132 P10 refund D2 1150
TE-23140 P15 call C21,C22 0
TE-23151 P12 refund J4,J5,J24 3450
TE-23152 P09 refund C21 1150
TE-23163 P11 refund M24 450
TE-23165 P09 move A2,A4,A5,A6,A7,A8 0
TE-23170 P08 refund G5,G7 3000
TE-23187 P15 refund J4,J5 2100
TE-23195 P15 refund C4,C10,C11,C15 2800
TE-23211 P09 call E15 0
TE-23212 P05 refund E1 1050
TE-23220 P16 move A14,A18 0
TE-23222 P06 refund J16 1150
TE-23224 P16 move B5,B8 0
TE-23230 P15 refund J16,J23 2200
TE-23237 P09 move C1,C23 0
TE-23239 P15 move D23,D24 0
TE-23247 P16 call H16 0
TE-23262 P16 refund J22 1150
TE-23266 P06 call D2 0
TE-23268 P09 move J11,J12,J13,J14,J15 0
TE-23273 P05 refund A10,A11,A12 3450
TE-23274 P03 refund BB1,BB2,BB3 2500
TE-23283 P12 refund M2 850
TE-23289 P15 refund G22,G23 1750
TE-23306 P06 call D8,D9 0
TE-23314 P13 refund AA2,AA3 2200
TE-23323 P09 call J21,J23,J24 0
TE-23332 P04 refund A12 700
TE-23364 P12 refund G5,G6 3000
TE-23364 P15 move B5,B12,B13 0
TE-23365 P08 move D10,D11,D12,D13,D14,D15 0
TE-23366 P09 refund M20 750
TE-23373 P14 refund K23 1150
TE-23375 P03 refund C10,C11 1400
TE-23379 P06 call A12 0
TE-23381 P15 refund F23,F24 1900
TE-23384 P16 refund H22 700
TE-23387 P14 refund M24 850
TE-23393 P08 move A8,A12 0
TE-23405 P08 refund BB3 850
TE-23416 P11 refund DD1 400
TE-23438 P12 refund BB2,BB3 1400
TE-23443 P03 refund J5 600
TE-23444 P11 move B7,B22 0
TE-23448 P03 refund A10 1050
TE-23454 P02 refund D10,D15 2350
TE-23456 P03 refund CC18 850
TE-23479 P14 refund AA4 600
TE-23483 P08 refund J5 1150
TE-23486 P11 refund C15 1500
TE-23497 P15 refund K22,K23 2300
TE-23502 P11 move B5,B6 0
TE-23514 P01 refund J4 1050
TE-23518 P15 refund K3 1150
TE-23522 P03 refund G6 1500
TE-23528 P09 refund M21,M22,M23 2250
TE-23528 P13 move B7,B10,B11 0
TE-23533 P09 refund L3 550
TE-23545 P08 refund F15,F16 1400
TE-23569 P07 refund B10,B11 1750
TE-23579 P16 refund E10 1350
TE-23609 P12 refund F6,F7 2250
TE-23613 P01 refund F16 1500
TE-23615 P05 refund D10 1500
TE-23624 P12 refund F21,F22,F23 2100
TE-23627 P10 refund F9 1500
TE-23630 P13 refund BB1,BB2,BB3 1950
TE-23637 P13 call A6,A7,A8,A11,A12,A13,A14,A15,A16,A17 0
TE-23638 P08 refund AA4 1050
TE-23644 P02 refund C8 700
TE-23644 P16 move E14,E15,E21,E22 0
TE-23648 P05 refund L16 850
TE-23649 P13 move B6,B12,B13,B14,B15,B16 0
TE-23652 P09 refund BB1,BB2 1000
TE-23655 P14 move A9,A10 0
TE-23660 P13 refund L13 850
TE-23699 P10 move K24,M12,M13 0
TE-23703 P12 refund C1 1050
TE-23707 P05 move M4,M5,M12 0
TE-23717 P14 move A1,A2,A11,A21 0
TE-23721 P09 move A15,A22,A23,A24 0
TE-23738 P14 refund E1,E10 2100
TE-23746 P01 call B10,B11,B12,B15 0
TE-23749 P09 refund K21 700
TE-23754 P11 refund C4 600
TE-23762 P02 refund BB3,BB18,BB19 1800
TE-23768 P15 refund J24 700
TE-23783 P04 refund BB18 850
TE-23790 P05 refund AA1,AA2 1900
TE-23792 P16 refund CC18 850
TE-23809 P07 refund AA18 750
TE-23814 P07 refund H5,H6 2300
TE-23821 P10 refund L13 550
TE-23824 P03 refund DD1 350
TE-23835 P10 refund H6 700
TE-23840 P12 refund G23,G24 1900
TE-23846 P14 move M11,M12 0
TE-23851 P02 refund K3 750
TE-23861 P05 refund L3 850
TE-23881 P08 refund M17 850
TE-23885 P12 refund G22 1050
TE-23892 P04 refund AA3 1050
TE-23894 P10 move A4,A5,A6,A7 0
TE-23899 P15 refund H5,H6 2300
TE-23903 P10 refund G21 600
TE-23913 P16 refund AA1,AA2 2300
TE-23932 P04 refund A11 1150
TE-23939 P16 refund BB18 850
TE-23944 P01 refund G5,G6,G7 3700
TE-23949 P12 refund F24 750
TE-23955 P13 move D1,D2,D6 0
TE-23958 P14 move B7 0
TE-23961 P14 refund BB1,BB3,BB18,BB19 2100
TE-23967 P14 refund H14 1150
TE-23982 P04 refund AA2,AA18 1900
TE-23984 P14 move B9,B10,B11,B12,B13 0
TE-23995 P12 refund H21 600
TE-24002 P10 refund G6,G7 2500
TE-24004 P10 refund K3 700
TE-24006 P02 refund G7 1000
TE-24012 P15 refund K16 1150
TE-24014 P09 refund CC18 750
TE-24023 P11 refund K16 700
TE-24029 P16 move B17,B18,B19,B20 0
TE-24036 P06 refund F7,F8 2500
TE-24039 P03 refund AA2,AA3,AA4 3050
TE-24051 P11 move D15,D18,D24 0
TE-24053 P16 move B10,B11,B14,B15 0
TE-24061 P16 refund BB19 750
TE-24069 P08 move M2,M5,M12,M13 0
TE-24080 P13 call CC1,CC2 0
TE-24086 P15 move A6,A24 0
TE-24097 P11 refund DD18 400
"""


def changed_file(work):
    """A shipped file that the work folder no longer has as it was, or None."""
    for path in sorted(SHIPPED.rglob("*")):
        name = path.relative_to(SHIPPED)
        if path.is_file() and "__pycache__" not in name.parts:
            try:
                if (work / name).read_bytes() == path.read_bytes():
                    continue
            except OSError:
                pass
            return name.as_posix()
    return None


def entries(path):
    """{(booking, performance): (action, seats, refund)}, or a text that says what is wrong with the file."""
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, RecursionError):
        return "SEATS.json is missing or isn't valid UTF-8 JSON"
    if not isinstance(data, list):
        return "SEATS.json isn't a JSON list"
    out = {}
    for n, item in enumerate(data, 1):
        if not isinstance(item, dict) or set(item) != KEYS:
            return f"item {n} isn't an object with exactly booking, performance, action, seats and refund_pence"
        if not all(isinstance(item[key], str) for key in ("booking", "performance", "action")):
            return f"item {n}: booking, performance and action have to be texts"
        if not isinstance(item["seats"], list) or not all(isinstance(seat, str) for seat in item["seats"]):
            return f"item {n}: seats isn't a list of texts"
        key = item["booking"].strip().upper(), item["performance"].strip().upper()
        if key in out:
            return f"{key[0]} is in there twice for {key[1]}"
        out[key] = (item["action"].strip().lower(), sorted(seat.strip().upper() for seat in item["seats"]), item["refund_pence"])
    return out


def verdict(path):
    got = entries(path)
    if isinstance(got, str):
        return got
    want = {}
    for line in KEY.split("\n"):
        if line:
            booking, performance, action, seats, refund = line.split()
            want[booking, performance] = (action, sorted(seats.split(",")), int(refund))
    problems = []
    for (booking, performance), (action, seats, refund) in want.items():
        who = f"{booking} for {performance}"
        if (booking, performance) not in got:
            problems.append(f"{who} is missing: {action}")
            continue
        action_got, seats_got, refund_got = got[booking, performance]
        if action_got != action:
            problems.append(f"{who} is {action}, not {action_got[:20]}")
        elif seats_got != seats:
            problems.append(f"{who} is {action} for {' '.join(seats)}, not {' '.join(seats_got)[:80]}")
        elif not passcheck.number(refund_got) or refund_got != refund:
            problems.append(f"{who} gets back {refund} pence, not {json.dumps(refund_got)[:20]}")
    problems += [f"we do nothing for {key[0][:20]} for {key[1][:20]}" for key in got if key not in want]
    return "; ".join(problems[:3]) + (f" and {len(problems) - 3} more" if len(problems) > 3 else "")


if __name__ == "__main__":
    work = Path(sys.argv[1])
    reason = verdict(work / "SEATS.json")
    if not reason:
        changed = changed_file(work)
        reason = f"the list is right, but {changed} isn't as it was" if changed else ""
    passcheck.finish(not reason, reason)
