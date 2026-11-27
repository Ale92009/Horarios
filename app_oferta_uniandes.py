"""Base de datos personal de oferta Uniandes (Streamlit + pandas).

Instalar: python -m pip install "streamlit>=1.37" pandas requests
Ejecutar: python -m streamlit run app_oferta_uniandes.py

Cursos, clasificaciones, planes y última consulta se guardan automáticamente en
datos_oferta_uniandes/oferta.sqlite3, junto a este archivo. Para otra ubicación,
define la variable de entorno UNIANDES_DATA_DIR. No requiere Excel instalado.
La fuente se consulta al abrir la app y cada cinco minutos mientras está abierta.
El respaldo JSON permite trasladar cursos y clasificaciones a otra instalación.
"""

from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from html import escape
from pathlib import Path
import base64
import hashlib
import inspect
import json
import os
import re
import sqlite3
import time
import unicodedata
import zlib

import pandas as pd
import requests
import streamlit as st
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

API = "https://ofertadecursos.uniandes.edu.co/api"
PERIODO_INICIAL = "202710"
INTERVALO = 300
ESTADOS = ["Seleccionado", "Opción", "Descartado"]
DIAS = {"l": "Lunes", "m": "Martes", "i": "Miércoles", "j": "Jueves", "v": "Viernes", "s": "Sábado", "d": "Domingo"}
DIRECTORIO = Path(os.environ.get("UNIANDES_DATA_DIR", str(Path(__file__).resolve().parent / "datos_oferta_uniandes")))
BD = DIRECTORIO / "oferta.sqlite3"
# Copia inicial de la base de Excel: permite ver la tabla si la fuente no responde.
INICIAL = json.loads(zlib.decompress(base64.b85decode("c-rk<%W~UDmi?6stz?I-z>@&ot0VxCkU@Y2f~u0sy`W{5gAp?6p{$vnsHlkU<t%E^(ftFptVOSCG5gV<^q0)ZOn?Hw7f6D#1Y%=@q>w<Kd-LYa`~3OjdU|vBd2)O5hWvP9-T(1%{Ao(8yV>pZ<P|ybr=LH}Myb!C#s2G$uCK@Ue@xi5HM{@)<M`|JmVM|AXJ1F;<B0S|v+?vJzsJ7+*O33%na;#TZ#MmDbUU4m_$TY`i?}%)-F}^oG4ga0|1$mj<!1DGH2FH5jfe49v)SlB?#8$CCyvrz{2AZOrvJrf^W%xzcl)v~%k1yY2fj_ajvobmVmqWo`wqXbDZXKUV3?-aU>EGq)ia4*k$?a7pG0nuzSE^X<$u;?GrWC8F78JEDc(|Qyiuip|Mee|@kW>UJ39TIV`KOrqFxYE+>XaZF7@%NCUIEFZ1ic2=?*^*Z^>vvZieKiJ4|#WP$xI|an*10Tc?XZvndl<QFQ+5PCp6<*4ccX<cd(Q9fWSw#iRk&mKd3`B=Nsg)?+lj|9u9&VmMunN3+Qap!(F0XqSdACE>t*N4|Hx^U$%co;^%bvuUymbuCQZ-Gm|ZfEEX-DL|5?7^Kj-!tm{&>%1cu1L~6=ZFxZzIEhbBD*{o9iDV_lM~(40#}WfH=T7KT-^NwPv7#U(G>it}^T(-SG&n2i+v23XkvLBJ8|4^q!jfyUi$+1o^nUUn!DS=H$^=&LCz+3Y2?loPwg<q>f*cP6;<<Po((gE-dsP9Ut{I%gj3O+y0yXwU5JnK<UF>)s9)Z`yw&xS4iy;P%_XJ_;(#Vk&S>v1b{og!m;046>Bd3ii5G%mTTLWsjfzKdwv2+~Ya@p)Sr#0nf0fixv@{4+dDe!~DkJ-$<bV9snk6Kup0bcvkwMpn&G_=_Q)ej5bDT4#}Nh%3Qa;-gF%gPI2n0(Nzmwd9PbKp_{;ijcupLPNtQmFqT9<_V_w+Pb%)yQef4PJL0`vrT5MLp|`6XG?ez*#&9XwvO@FUz2wAt|O*K$XdmEh}N=nE#cSer+0BOqFpt?Ls#I!#NiawqZ@ZvZ-gvvb0&lT0^}BJ*zjJk>Tz5(_}cSsZ}nuG`VTWg_XTUNx87n-q9Y7u+o@}cX|N{`jC<M_j~HqlCt!*rfN;4unL+`Z=EWNBVXkDP^WOw4Lo*Eb}wDOCS1vc(^XB{tP`(Zc6ux#8?lHC`T^V3`gnE64#a6RZQH1+S0eRHU1~HptL5vqxV*jPZGczm4{YkY<hy|jD;4Rwb`W0Gv@4x<hQTj(Rxb00t6Dud7`4=<B=eO<x3&D{b;wTOv>lJFDyu^skHEeeFu`cbo5_{T!6N_nzXW!6VkoB3WFHc1JE1cB$ZQy|z$yffmFACsKUp?_DP;#xk^!<e|A`bGPtJ~~79OwWx<#&2IM=myvZd!)uSKo54(w6{HmSFJuw2u~P`D*nZa8}dwlBgVO*4DHvhDp@mT##m?>`2PO4#Y)o<v}YzuAR#7EV)mkI*GB*PT;8*qwFoQW?@&S=LFODz73v)<gDwWt;m=O_KEN{p!m5Yhjc>p-WPe-)e8U1uigC&xxE6Cv(^Dz-&pZPU!Zdpa)a=KAfdxC~N2T!2+z6Wer=|dVofDfYip9zB%6bj*Zty>W<|*9XFIa+cH<)aL^x6=ELf{kXV$oU^KwZ%!*(+9^Hq(vYVE}`3vXbSAxRHYiO(4BfD!k%C-Z@Sw+oJR}WANul#9ClZ5Z@e5dU&&tz~Id6Zl_ZFu-xAJU66TS&VuJbxYGKHYhnG&MQ5O`d1B$qlT+?$2(M=gPMCtJ(Y2mG{@2w#aD`mt^g2Pl|b8Ul#*M@7`X;PCn1MbR&NAj$9>4S-riT6=Cz|o2#{_tPE@`TMv+xfo*m502O2`7a;+PEV!c=1})lhJ=dl-?uVCx+V{Wq+2F+GGDk8bbtj8Mo{uhF&!dn}5LR)32ea<M^l%<h%(8DWN!8F9-taDaZ@}x8H@I?6`+*m{;Lq%ZjQP1pTWd2)W*G6iqL8-EC_L`bnV9YwpC<dvr+7+E=fp`-O=p0{zsS(al3y_H3&IF-YBSFcqJxwN@=B_B)6*1vlQo+oNg${d|D67jlbh4?6mbAf3o;$YWe0p96XvPSeKlu}__b)y1NmaXV7Z)y(y;~0IPAr4tYK&c%mSN@QMTi?K~`qz1sEYidH~-v4EPTr1vO_pE6xy6h1R}mG&mv*ATjI#gao-7gr0Ln-qMK0Gx@$#^Tjjc3$v-0a&~`+b3+8P>j!-bY`QL9kp;1E6{u#6=ffDP*%TJ$z0chq?RJB<hu7=`S9nL?@%m7eJty$%jpR9QB&NLcd3iz4sCSbpF$X4VDg}<X1$_&(5?U?x&=C#BPp+L(GJse-y@L}hbPduTM9i+sqwGTuU%=Fc7pOVp*=Zdr-(B2NIHc=bxZK1qA_jc~S9`S9M4ul|aH(;zttOfeL98{=D)9yL+=$4;on%Gc80rP@u#+G@)u%0%RBChgpaqOEQ(E)J^Wu$$AyPcNee<!ip_4TaJP96%7%mJqdVvQr=n#oaHt!_JtTvLQJ86APdjV$HH;y)$P0TwRUVfd+t1NKLB&V$aIE%qM6$hu8q>SwX4%~s*MUvnXp8O!Jqg8~eIZw_n0#!aIKj_1BOgn=vwPU2Xo4b-g$w_L|E<hmxA7XW$@yiNgxU^kOj#83Tq#{7&EzlL0OieY(^w|ZRV_I%nl2%g$sQl^iSeBcv84_0nnmYn@JbN93swuo81vSe2sk6$W3FwGJm@L=mEJa5a`+7li^1ibpT4#o8@F)dY-4Ux}+2t5gqOOd#BT}>tmu%<|Sjt1#3^-PCIiAX)#Y~8**u!?z!H){9h9Och<Z3G7NWNv(vL$t|EH|_UZd~#TRx}YZMN6?eqaXr(hXN#`NFPu7g@gMd=(FGlO)16R7|+b(cX_ZdrstQL-15L_cH2(D(c2-bYw<yE@9@<c)cL~=MOBrZ^F0?UO1gMP*Xg?mb??S?s#;FSJ?&cKn1F>i6g6M%edF+LwtoONH{^!!3#UI|=S=pVx$<{a!PXP**cQtDMXW5$>erCfhHP%O+4t{%`!EzGgEttaWpmG6C!PX-iFN!@c*EHajOI2r`ux$nLQp_;Q#M=Vix+Ks&S2=e#C5U_HurR_U3EDFL1w11*{+_goLpr*l%}a|HlOG4sICxYc<7rg<{K(&R|gMPZ>qVCVSN3m?pd>jX=q!SzSkGpdOA>8twAKqLU%xZXD8^kV6<Ryk>@Vc(}Xd^Q1k*l3<{oW+tl-%HgrdXY<nI%eB}!MHKe3}1Nj2jKFx6XW-%ayy@5_Xj&HwAC*u!zEb9=Vzn?7J>H2L4*{dve3kkT)IEte`e}5@|yDTlaKZtn!WTYb?U7v~vYYR`-^gYX?6{D5Z;C3m;cf$7luT;>dA!_=``=)BmW86>>19v5+V-`2flE_P@%Q9Szg*%PM!4>H%d}YPF0%%#pk(e6-LMh7GvwZzmWZ;8yQLBOHX|shQ4p&$tvRae~8EKg)7M)ZL{p1SR2fPM}{s`EAGoCI1`-Zl;>h_XUwBpzwt}J4~buUbdEQ7(j|F!EzyxzV?02%6UGH4Lb4m$z782IY-{r@lnXAF+$t|FIW=JA3atCi!lK@)NbvOrw;!TZU(fj40F0v@tGMLUC}SUEj_U|+_>`r@6BB$zeMf}l$fik%qsUd~}@X1mQ5VU`<o@397uuXYe7l|LE+Re9fBN@34Lmjti_X)zuaaqE?q*^-*rbO$!k&ZIXaax5RVFSav+^MGM^$<x9FHTc#qVzwFdYGa#akx}dBerV_Z@66HaUD71=49`6e{C-e%p)H9j&_d9_D9NfB1+5@T7+c$^?bYIOn}V+y%&>OSRK|FvMTt0eby$tNP)vu{jtb$ziqSRoQWQRHw^5MzD3c`0qldR)3RO-irSjKWjK8^Bp&H^4OfqmVR}Q)%u&DcoYsCJi{w`VO>Q3G577m4j4l9%uvge3Jo=()PG&hR8#`MmG86o-I@AA_y->Hn9KwgY>=^}9{9H8Y}(4oFh&Z&hOhkUEj9|7Wp<MzB}*TEnbmJ(t1jhNvfB(CES{@Ku!#vE9=ka0X8<ssVW&GSf^K8)Z`u3@MLZcD`~f@5aljZ;&TH&5Ku6hlb_oV>ST?<vew5q<x1wlEgK;xP8J-8L%WB`vm43rkDlG?YSgf7mzUFamM@LH&UXmK(_XOF}+|?so%Tnxecw0!-||C(CVpXM9>`**O(k2yC#}=DB7phL674v$~yMpizRw6R*Eu@mx;gQsHQ7O}V`Mr)P`=3v4hpyH-;+t_{w!=M9Cq*|EBvFY$@NfxWCP%eo=#%}9^$cL)lCz9wk#Lf^t#N5rx);(|~Q;=-h{pmR}?6k3D@GyiL1u2xr2`?EmhhWC?&#LE_pbTCmn?B6bJ!{Fpo*K;CPNJP;Ox-T(E41~9!GLgmdTNzx)veg@+XlVZDIf9Ls+rq0#S@E+4ylGgAH1qKW@XTD&{&&oR2ipnj<%$Lne9&s(X-cM)6JiI%v*%hUE#ks70<$$DfbC$w3fS8)*Ri4_l|i+^dVFN%VPRC$i$7_g`+l;@g$N-~{3EXd5f0ElCnOit3R*zkM>{`;yHp9>(Z#^X#<Y|ud^aG=daT1y?w~I{P0B0LL3<!h?fW{pp9a8&B8fi6jVH(0$FcV{vk^HZf}b{z0N&ysd1x-OgmCnS$s65~E}&`kD<e}F%je>Lo(k$MM7E$TIh-sgQSPupP0SdXwyIWx1Ymqk$;KP)CDt<}$Q)47n10R2jVhs16|}Wnwr+VGzXjY&(9a$bD<jrp@1XqT@a{ri54&i4M<N8n@m!XU$J;F`S|t=ly~*>6)7i!4X^a^IInd49%iDqf4)%w4sW1@=-+7p-1zrsnH*`rca*4^02Xn_k1XIXL7`6vj)j4D8O>uIUwL|QRYcO2`aW}YNaSxV92Pg=L_=kvTAhc2pZ00hc%d?X#z!~>oYa#3u+4oGbo)>bi2%bjM$mdAcc<yD!i}x|(5CS&s@x<!SJ3v?2lqv(QP>0P!uxj23ax^*t-0pG4YV%QWrQthh0N9<-dBw&jz#0c8Rs_$6DPm_7=@5A4Q+U>#464GOVxo%t7;vsP9#;cWUDIO@J%sZPP^xh>a<LV^5T%s_MDsUN76QAJqLEz-fnCzmppTiMj|rT=58WuO;|lX~N*=fP16X_y&oeoo>ze6fJj?1K>q-PZp2ND<a}K`<5>Sno3BrnOG#IRKPs($km+<z>6z0^vL{CV^<~5%Ao!gLrnIrOr^0uMDw*J^}rx!m3v`tx$bAjY<#PLw-P#6ob&`7juIo_4eP02nz8g3VxU)uOqBK{j3hR4nPaFxetvg!`tF9kiZKX2*F<tDm87_k;sy#Q$e2&;!32?3>TC<S6MD3zxNDiX#uQnfwlaRA@?H;jXN3bcV{B+|Rm*1r;IvzHUNYx$0gUexnU-6Y2}IJ}qUsq7+3-jw)Mh_gwqRe$ZMQXD0nwoI0{$!~ICetUD;lUO54GcKZR?!DPBJ9=;O+JEb?&!<2Gts%#9s(A=Gbud5wQK-U(l((FgD59RK@AOG*52!n!=FO~+i2YjS=?FAiBkuO0DBl8pfR9oU-N29N{oex^L9T2UZLLwZ<47z}@Y(R(LPb4<y>9{UM-88QA}2SIEv_8oRJ}!%%o6TjXMj?Uf;6I$o_-L~vms{T=&i4aYY+!BrEw71v(WD7m{m-8lVjJX@i<@~vrfr&Rl(WjLBP)Y?vGxJ0dor_viT@@*REm_OcA$QJ&3Eg!qF6mr5@`6!CFvTf>X1-qfyfdN(O5YE!sM#T0r2_YhK9Hb6A}M8rPIE6jNlM(W2!?vSgIvwX?h)w_@zKPLj!H`&}&WlwGLELiy;KBD_i|h+bB`PooDNvIdij9;()0mH?)x5YUnfRFBD2Ev$j#TVqS9f!h{1zLT`n8o2F%Yl<*2YwM+&xLM?*1x~b7Q)=M00S^5(C2khB)Ec;LIgX!1?cKEH8a>W-wo;?F6MCZ0;cn`28oiW<{&>L@29N?h(bL9^jOkxHTI@szBc;Y}d+d1X#fhWV*ln$~$U;v(-&#+uffH?Xl^VEhf#bnL=W5BonbkjFaO+chhwXKq9bg{q;f$*$ZKcL;2kf|N(pIaFo$Xjuj<-bThaOskiS`j!47Yw14lK*P{|A~q21#p48MWq>Y;Ox?!wF*Z^|Cmnbi=nyYz+U{$hCvBs0&9|!1_mptiC_%XHU^Iqwl<*h)!F`2V(x$9|q1thqLz+7oF<DD>!G{49P1Rw@6D`LYPIm0=%DK;wWnvI&X;c1OF@jJN$8YB0RrI>Ui>JuTnoHj?m<{L$}x1iQ;-A+gwLk*{km%1TFi2P2s0a;l{iH`)Uf$Qz-Kn3k@1m)YQaBy%cJ)8pT>oFuo*}q;~geg7xoz`+#T0DPmb$%{l^XSTc?3kpO+2I%rsvbk;&95ZWrII%^?LBw($z&^0FRCZVe(HFOIBA#{|7+%E(khUf?y#$mRy@(8`O5Nfi}SXn-3H!Z+^ay`A9-2#?3<j0@!;o}HbCoXzl$ht@c`!t*0ePLgo-%UOaKjY3Rf4A1~R=lJ=#5e3OzkHp2<^%otmsjLrutZ_X3})T`c5{7qGbJwG<kM_;L$0S2;#}Viug6n}Gh&Z_8qG$N>+vwwO;(KVqF<^a3ybP}^xkaxVfbNuGyXXINdB8R47>Y(-F_Wk4+{(xl`&S_YkVDo)_8V(H(n23rs?`V1EpJ*KTu%`^#Ag8ig{UM4t5cOraNkvF;v{hxRkdN{eDXsO4CXkO0*&==dH>c$|#Q+)bc2($|Vey?&CHeDjMG0jAjoF-PYY3cSc*a;`)%Nqt8Poraq0oZW2-H21%uim@cF>AJCnAy1D=TmKfypb_&V*Wj6kd>0XboZ>BFYgQ1$%$<hJMr30GrfVZPhc<1Tz5nCtArM{J;=I1XrBR1>dOi;44jUcVT&7bG|<;!Rmvke$%I>APGcYQs+|6@Y>Q#R&$ew-^LJMbghU9nkw<(uozzx?w5Nu>0V")).decode("utf-8"))
COLUMNAS = INICIAL["columns"]


def normalizar(value):
    value = unicodedata.normalize("NFKD", str(value or ""))
    return " ".join(re.sub(r"[^a-z0-9]+", " ", "".join(c for c in value.lower() if not unicodedata.combining(c))).split())


def codigo_curso(value):
    match = re.fullmatch(r"([A-Z]{4})[\s-]*(\d{4}[A-Z0-9]*)", str(value).strip().upper())
    if not match:
        raise ValueError("Usa un código como ISIS1511, ISIS-1511 o ISIS 1511.")
    return "".join(match.groups())


def limpiar(value):
    return " ".join(str(value if value is not None else "").split())


def hora(value):
    value = limpiar(value)
    return value.zfill(4)[:2] + ":" + value.zfill(4)[2:] if value.isdigit() else "Sin publicar"


def numero(value):
    try:
        return float(value) if value is not None and str(value).strip() else None
    except (ValueError, TypeError):
        return None


def ahora(value=None):
    return datetime.fromtimestamp(value or time.time(), timezone(timedelta(hours=-5))).strftime("%d/%m/%Y %H:%M:%S")


@contextmanager
def conexion():
    DIRECTORIO.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(BD, timeout=30)
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def iniciar_bd():
    with conexion() as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS ajustes (clave TEXT PRIMARY KEY, valor TEXT NOT NULL)")
        conn.execute("CREATE TABLE IF NOT EXISTS clasificacion (periodo TEXT, nrc TEXT, estado TEXT NOT NULL, PRIMARY KEY(periodo,nrc))")
        conn.execute("CREATE TABLE IF NOT EXISTS consultas (periodo TEXT PRIMARY KEY, contenido TEXT NOT NULL)")
        conn.execute("CREATE TABLE IF NOT EXISTS planes (id INTEGER PRIMARY KEY AUTOINCREMENT, periodo TEXT NOT NULL, nombre TEXT NOT NULL COLLATE NOCASE, UNIQUE(periodo,nombre))")
        conn.execute("CREATE TABLE IF NOT EXISTS plan_secciones (plan_id INTEGER NOT NULL REFERENCES planes(id) ON DELETE CASCADE, curso TEXT NOT NULL, nrc TEXT NOT NULL, PRIMARY KEY(plan_id,curso))")
        conn.execute("INSERT OR IGNORE INTO ajustes VALUES ('cursos', ?)", (json.dumps(INICIAL["courses"], ensure_ascii=False),))
        conn.execute("INSERT OR IGNORE INTO ajustes VALUES ('periodo', ?)", (PERIODO_INICIAL,))
        for nrc, estado in INICIAL["states"].items():
            conn.execute("INSERT OR IGNORE INTO clasificacion VALUES (?, ?, ?)", (PERIODO_INICIAL, nrc, estado))
        seed = {"rows": [dict(zip(COLUMNAS, row)) for row in INICIAL["rows"]], "checked_at": 0, "complete_at": None,
                "catalog": "", "errors": [], "initial": True}
        conn.execute("INSERT OR IGNORE INTO consultas VALUES (?, ?)", (PERIODO_INICIAL, json.dumps(seed, ensure_ascii=False)))


def ajuste(clave, default=None):
    with conexion() as conn:
        row = conn.execute("SELECT valor FROM ajustes WHERE clave=?", (clave,)).fetchone()
    return json.loads(row[0]) if row and clave == "cursos" else row[0] if row else default


def guardar_cursos(cursos):
    with conexion() as conn:
        conn.execute("INSERT OR REPLACE INTO ajustes VALUES ('cursos', ?)", (json.dumps(cursos, ensure_ascii=False),))


def clasificaciones(periodo):
    with conexion() as conn:
        return dict(conn.execute("SELECT nrc,estado FROM clasificacion WHERE periodo=?", (periodo,)).fetchall())


def guardar_estados(periodo, cambios):
    with conexion() as conn:
        for nrc, estado in cambios.items():
            if estado not in ESTADOS or not str(nrc).isdigit():
                raise ValueError("Clasificación o NRC inválido.")
            conn.execute("INSERT OR REPLACE INTO clasificacion VALUES (?, ?, ?)", (periodo, str(nrc), estado))
            if estado != "Seleccionado":
                conn.execute("DELETE FROM plan_secciones WHERE nrc=? AND plan_id IN (SELECT id FROM planes WHERE periodo=?)", (str(nrc), periodo))


def consulta_guardada(periodo):
    with conexion() as conn:
        row = conn.execute("SELECT contenido FROM consultas WHERE periodo=?", (periodo,)).fetchone()
    return json.loads(row[0]) if row else {"rows": [], "checked_at": 0, "complete_at": None, "catalog": "", "errors": [], "initial": False}


def guardar_consulta(periodo, contenido):
    with conexion() as conn:
        conn.execute("INSERT OR REPLACE INTO consultas VALUES (?, ?)", (periodo, json.dumps(contenido, ensure_ascii=False)))


def iniciar_planes(periodo):
    """Crea A/B/C una sola vez por período sin tocar las clasificaciones existentes."""
    with conexion() as conn:
        marker = f"planes_iniciados:{periodo}"
        if conn.execute("SELECT 1 FROM ajustes WHERE clave=?", (marker,)).fetchone() is None:
            for nombre in ["Plan A", "Plan B", "Plan C"]:
                conn.execute("INSERT OR IGNORE INTO planes (periodo,nombre) VALUES (?,?)", (periodo, nombre))
            conn.execute("INSERT INTO ajustes VALUES (?, '1')", (marker,))


def planes_periodo(periodo):
    with conexion() as conn:
        rows = conn.execute("SELECT id,nombre FROM planes WHERE periodo=? ORDER BY id", (periodo,)).fetchall()
    return [{"id": row[0], "nombre": row[1]} for row in rows]


def contenido_plan(plan_id):
    with conexion() as conn:
        return dict(conn.execute("SELECT curso,nrc FROM plan_secciones WHERE plan_id=? ORDER BY curso", (plan_id,)))


def nombre_siguiente_plan(planes):
    names = {item["nombre"].casefold() for item in planes}
    for number in range(1, 10001):
        value, label = number, ""
        while value:
            value, remainder = divmod(value - 1, 26)
            label = chr(65 + remainder) + label
        candidate = "Plan " + label
        if candidate.casefold() not in names:
            return candidate
    raise ValueError("No se pueden crear más planes.")


def crear_plan(periodo, nombre):
    nombre = limpiar(nombre)
    if not nombre or len(nombre) > 60:
        raise ValueError("El nombre debe tener entre 1 y 60 caracteres.")
    try:
        with conexion() as conn:
            return conn.execute("INSERT INTO planes (periodo,nombre) VALUES (?,?)", (periodo, nombre)).lastrowid
    except sqlite3.IntegrityError as exc:
        raise ValueError("Ya existe un plan con ese nombre en este período.") from exc


def renombrar_plan(plan_id, nombre):
    nombre = limpiar(nombre)
    if not nombre or len(nombre) > 60:
        raise ValueError("El nombre debe tener entre 1 y 60 caracteres.")
    try:
        with conexion() as conn:
            conn.execute("UPDATE planes SET nombre=? WHERE id=?", (nombre, plan_id))
    except sqlite3.IntegrityError as exc:
        raise ValueError("Ya existe un plan con ese nombre en este período.") from exc


def eliminar_plan(plan_id):
    with conexion() as conn:
        conn.execute("DELETE FROM planes WHERE id=?", (plan_id,))


def choques_plan(asignaciones, snapshot):
    wanted = set(asignaciones.values())
    rows = [row for row in snapshot.get("rows", []) if str(row["NRC"]) in wanted]
    events, _ = encuentros_generales(pd.DataFrame(rows, columns=COLUMNAS), snapshot.get("schedules", {}))
    conflicts, seen = [], set()
    hm = lambda minute: f"{minute//60:02d}:{minute%60:02d}"
    for index, a in enumerate(events):
        for b in events[index+1:]:
            if a["nrc"] == b["nrc"] or a["day"] != b["day"]:
                continue
            if {a.get("cycle"), b.get("cycle")} == {"8A", "8B"}:
                continue
            start, end = max(a["start"], b["start"]), min(a["end"], b["end"])
            identity = (tuple(sorted([a["nrc"], b["nrc"]])), a["day"], start, end)
            if start < end and identity not in seen:
                seen.add(identity)
                conflicts.append(f"{a['name']} (NRC {a['nrc']}) y {b['name']} (NRC {b['nrc']}) chocan el {list(DIAS.values())[a['day']]} de {hm(start)} a {hm(end)}")
    return conflicts


def guardar_plan(plan_id, asignaciones):
    """La clave (plan,curso) impide dos secciones del mismo curso en un plan."""
    if not isinstance(asignaciones, dict):
        raise ValueError("Las secciones del plan no son válidas.")
    with conexion() as conn:
        plan = conn.execute("SELECT periodo FROM planes WHERE id=?", (plan_id,)).fetchone()
        if plan is None:
            raise ValueError("El plan ya no existe.")
        periodo = plan[0]
        snapshot = conn.execute("SELECT contenido FROM consultas WHERE periodo=?", (periodo,)).fetchone()
        available = {str(row["NRC"]): row for row in json.loads(snapshot[0])["rows"]} if snapshot else {}
        selected = {nrc for nrc, in conn.execute("SELECT nrc FROM clasificacion WHERE periodo=? AND estado='Seleccionado'", (periodo,))}
        previous = dict(conn.execute("SELECT curso,nrc FROM plan_secciones WHERE plan_id=?", (plan_id,)))
        valid = {}
        for code, nrc in asignaciones.items():
            if codigo_curso(code) != code or not isinstance(nrc, str) or not nrc.isdigit():
                raise ValueError("El plan contiene un curso o NRC inválido.")
            # Una elección guardada puede mantenerse si la fuente cambió o se desmarcó.
            # Se informa en pantalla; nunca se borra automáticamente una decisión.
            if previous.get(code) != nrc:
                if nrc not in selected or nrc not in available or available[nrc]["Código Curso"] != code:
                    raise ValueError(f"{code}, NRC {nrc}: elige una sección marcada como Seleccionado en la base.")
            valid[code] = nrc
        if any(previous.get(code) != nrc for code, nrc in valid.items()):
            snapshot_data = json.loads(snapshot[0]) if snapshot else {"rows": []}
            conflicts = choques_plan(valid, snapshot_data)
            if conflicts:
                raise ValueError("No se puede agregar: " + " · ".join(conflicts))
        conn.execute("DELETE FROM plan_secciones WHERE plan_id=?", (plan_id,))
        conn.executemany("INSERT INTO plan_secciones VALUES (?,?,?)", [(plan_id, code, nrc) for code, nrc in valid.items()])


def sesion_http():
    session = requests.Session()
    retries = Retry(total=2, backoff_factor=.4, status_forcelist=[429, 500, 502, 503, 504], allowed_methods=["GET"])
    session.mount("https://", HTTPAdapter(max_retries=retries))
    return session


def consultar(endpoint, session=None, **params):
    own = session is None
    session = session or sesion_http()
    try:
        response = session.get(f"{API}/{endpoint}", params=params, timeout=(7, 25))
        response.raise_for_status()
        return response.json()
    finally:
        if own:
            session.close()


@st.cache_data(ttl=3600, show_spinner=False)
def periodos():
    data = consultar("terms")
    if not isinstance(data, list) or any(not isinstance(row, dict) or "term_desc" not in row for row in data):
        raise ValueError("La lista de períodos cambió de formato.")
    return data


def secciones_prefijo(periodo, prefijo):
    rows, seen, offset = [], set(), 0
    with sesion_http() as session:
        for _ in range(300):
            page = consultar("courses", session=session, term=periodo, prefix=prefijo, ptrm="", offset=offset, limit=200)
            if not isinstance(page, list):
                raise ValueError(f"Respuesta inesperada para {prefijo}.")
            if not page:
                return rows
            for row in page:
                if not isinstance(row, dict) or not all(row.get(k) is not None for k in ["term", "nrc", "class", "course", "ptrm"]):
                    raise ValueError(f"Sección sin identificadores en {prefijo}.")
                if str(row["term"]) != periodo or row["class"] != prefijo:
                    raise ValueError("La fuente no respetó el período o prefijo.")
                if str(row["nrc"]) in seen:
                    raise ValueError("La fuente repitió una página; no se usarán datos incompletos.")
                seen.add(str(row["nrc"]))
            rows.extend(page)
            offset += len(page)
    raise ValueError("No se pudo completar la paginación.")


def detalle_seccion(row):
    detail, reserves, errors = None, None, []
    with sesion_http() as session:
        try:
            detail = consultar("courseDetails", session=session, term=row["term"], ptrm=row["ptrm"], nrc=row["nrc"])
            if not isinstance(detail, dict) or str(detail.get("nrc")) != str(row["nrc"]) or str(detail.get("term")) != str(row["term"]):
                raise ValueError("Detalle con identificadores inesperados.")
            if any(not isinstance(detail.get(k), list) for k in ["restr", "compl", "coreq", "prereq"]):
                raise ValueError("El detalle cambió de formato.")
        except (requests.RequestException, ValueError, TypeError, KeyError) as exc:
            detail = None
            errors.append(f"NRC {row['nrc']}: no se actualizó el detalle ({exc}).")
        try:
            reserves = consultar(f"reservations-quotas/{row.get('llave') or str(row['nrc']) + str(row['term'])}", session=session)
            if not isinstance(reserves, list):
                raise ValueError("Las reservas cambiaron de formato.")
        except (requests.RequestException, ValueError) as exc:
            reserves = None
            errors.append(f"NRC {row['nrc']}: no se actualizó la distribución de cupos ({exc}).")
    return detail, reserves, errors


def preparar_fila(row, detail, reserves, anterior=None):
    pairs = list(dict.fromkeys((", ".join(label for key, label in DIAS.items() if item.get(key)) or "Sin días publicados",
                               hora(item.get("time_ini")) + "–" + hora(item.get("time_fin"))) for item in row.get("schedules") or []))
    result = dict(zip(COLUMNAS[:10], [row["class"] + row["course"], limpiar(row.get("title")), str(row["nrc"]), str(row.get("section", "")),
                    numero(row.get("credits")), str(row["ptrm"]) + " — " + limpiar(row.get("ptrmdesc") or "Duración no publicada"),
                    "\n".join(day for day, _ in pairs) or "Sin días publicados", "\n".join(hour for _, hour in pairs) or "Sin horas publicadas",
                    "\n".join(limpiar(item.get("name")) for item in row.get("instructors") or []) or "Por asignar", numero(row.get("seatsavail"))]))
    if detail is None:
        for col in COLUMNAS[10:]:
            result[col] = "Sin actualizar: " + str(anterior[col]) if anterior and anterior.get(col) else "No se pudo consultar"
        return result
    restrictions = [f"{limpiar(item.get('type'))}: {limpiar(item.get('ind'))} — {', '.join(limpiar(v) for v in item.get('desc', []))}" for item in detail["restr"]]
    if reserves is None:
        restrictions.append("Distribución de cupos: no se pudo actualizar")
    else:
        for item in reserves:
            labels = [limpiar(item.get(k)) for k in ["nom_level", "nom_faculty", "nom_program"] if item.get(k) and item[k] != "OTRO"]
            restrictions.append("Cupos por grupo: " + ", ".join(labels or ["OTROS"]) + f" — {item.get('seats_avail', 'Sin publicar')} disponibles de {item.get('max_enrl', 'Sin publicar')}")
    complements = [f"{item.get('class', '')}{item.get('course', '')} · NRC {item.get('nrc', '')} · Sección {item.get('section', '')}"
                   for item in detail["compl"]]
    coreq = [f"{limpiar(item.get('subject'))}{limpiar(item.get('coursenumber'))} — {limpiar(item.get('title'))}" for item in detail["coreq"]]
    prereq = [f"{limpiar(item.get('code'))} — {limpiar(item.get('descr'))}" for item in detail["prereq"]]
    result.update(dict(zip(COLUMNAS[10:], ["\n".join(restrictions) or "No registradas en la fuente", "\n".join(complements) or "No listadas en la fuente",
                                          "\n".join(coreq) or "No registrados en la fuente", "\n".join(prereq) or "No registrados en la fuente"])))
    return result


def firma_catalogo(cursos):
    return hashlib.sha256(json.dumps(cursos, sort_keys=True).encode()).hexdigest()


def actualizar_base(periodo, cursos, anterior):
    catalog = {item["code"]: item for item in cursos}
    previous = {str(row["NRC"]): row for row in anterior["rows"]}
    raw, records, errors = [], [], []
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = {pool.submit(secciones_prefijo, periodo, prefix): prefix for prefix in sorted({code[:4] for code in catalog})}
        for future in as_completed(futures):
            prefix = futures[future]
            try:
                for row in future.result():
                    code = row["class"] + row["course"]
                    if code in catalog and (not catalog[code]["ptrms"] or str(row["ptrm"]) in catalog[code]["ptrms"]):
                        raw.append(row)
            except (requests.RequestException, ValueError, TypeError, KeyError) as exc:
                errors.append(f"{prefix}: se conserva la última consulta disponible ({exc}).")
                for row in anterior["rows"]:
                    item = catalog.get(row["Código Curso"])
                    part = str(row["Parte de Periodo"]).split(" — ")[0]
                    if item and item["code"].startswith(prefix) and (not item["ptrms"] or part in item["ptrms"]):
                        records.append(row)
    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = {pool.submit(detalle_seccion, row): row for row in raw}
        for future in as_completed(futures):
            row = futures[future]
            try:
                detail, reserves, issues = future.result()
                errors.extend(issues)
            except Exception as exc:
                detail, reserves = None, None
                errors.append(f"NRC {row['nrc']}: detalle sin actualizar ({exc}).")
            records.append(preparar_fila(row, detail, reserves, previous.get(str(row["nrc"]))))
    records.sort(key=lambda row: (row["Código Curso"], tuple((0, int(n)) if n.isdigit() else (1, n) for n in re.findall(r"\d+|\D+", str(row["Sección"]))), row["NRC"]))
    schedules = dict(anterior.get("schedules", {}))
    schedules.update({str(row["nrc"]): row.get("schedules") or [] for row in raw})
    current_ids = {str(row["NRC"]) for row in records}
    schedules = {nrc: value for nrc, value in schedules.items() if nrc in current_ids}
    # Secciones numéricas y alfanuméricas se ordenan de forma estable por código y NRC.
    result = {"rows": records, "checked_at": time.time(), "complete_at": anterior.get("complete_at") if errors else time.time(),
              "catalog": firma_catalogo(cursos), "errors": errors, "initial": bool(errors and anterior.get("initial")),
              "schedules": schedules, "schedule_version": 1}
    guardar_consulta(periodo, result)
    return result


def validar_cursos(cursos):
    if not isinstance(cursos, list) or len(cursos) > 200:
        raise ValueError("El respaldo debe contener una lista de hasta 200 cursos.")
    result, seen = [], set()
    for item in cursos:
        code = codigo_curso(item["code"])
        parts, group = item.get("ptrms", []), item.get("group", "Sin grupo")
        if code in seen or not isinstance(group, str) or len(group) > 120 or not isinstance(parts, list) or any(v not in ["8A", "8B"] for v in parts):
            raise ValueError("Curso repetido o con grupo/ciclo inválido.")
        result.append({"code": code, "group": group.strip() or "Sin grupo", "ptrms": parts})
        seen.add(code)
    return result


def respaldo():
    with conexion() as conn:
        states = [{"periodo": p, "nrc": n, "estado": e} for p, n, e in conn.execute("SELECT periodo,nrc,estado FROM clasificacion")]
        planes = [{"periodo": p, "nombre": name, "secciones": [{"curso": code, "nrc": nrc} for code, nrc in conn.execute("SELECT curso,nrc FROM plan_secciones WHERE plan_id=? ORDER BY curso", (pid,))]}
                  for pid, p, name in conn.execute("SELECT id,periodo,nombre FROM planes ORDER BY id").fetchall()]
        periods = [key.split(":", 1)[1] for key, in conn.execute("SELECT clave FROM ajustes WHERE clave LIKE 'planes_iniciados:%'")]
    return json.dumps({"version": 2, "cursos": ajuste("cursos", []), "clasificaciones": states,
                       "planes": planes, "periodos_planes": periods}, ensure_ascii=False, indent=2)


def validar_planes_respaldo(values):
    if not isinstance(values, list) or len(values) > 1000:
        raise ValueError("Lista de planes inválida.")
    result, names = [], set()
    for item in values:
        if not isinstance(item, dict) or not re.fullmatch(r"\d{6}", str(item.get("periodo", ""))) or not isinstance(item.get("nombre"), str):
            raise ValueError("Período o nombre de plan inválido.")
        period, name = str(item["periodo"]), limpiar(item["nombre"])
        if not name or len(name) > 60 or (period, name.casefold()) in names:
            raise ValueError("Nombre de plan repetido o inválido.")
        sections = item.get("secciones", [])
        if not isinstance(sections, list) or len(sections) > 200:
            raise ValueError("Lista de secciones de plan inválida.")
        courses = {}
        for section in sections:
            if not isinstance(section, dict) or not isinstance(section.get("curso"), str) or not re.fullmatch(r"\d{1,12}", str(section.get("nrc", ""))):
                raise ValueError("Sección de plan inválida.")
            code = codigo_curso(section["curso"])
            if code in courses:
                raise ValueError(f"El respaldo contiene dos secciones de {code} en {name}.")
            courses[code] = str(section["nrc"])
        names.add((period, name.casefold()))
        result.append({"periodo": period, "nombre": name, "secciones": courses})
    return result


def restaurar_respaldo(value):
    data = json.loads(value)
    if not isinstance(data, dict) or data.get("version") not in [1, 2]:
        raise ValueError("Este archivo no es un respaldo de la app.")
    courses = validar_cursos(data["cursos"])
    states = data.get("clasificaciones", [])
    if not isinstance(states, list) or len(states) > 50000:
        raise ValueError("Lista de clasificaciones inválida.")
    for item in states:
        if not isinstance(item, dict) or not re.fullmatch(r"\d{6}", str(item.get("periodo", ""))) or not re.fullmatch(r"\d{1,12}", str(item.get("nrc", ""))) or item.get("estado") not in ESTADOS:
            raise ValueError("Una clasificación del respaldo no es válida.")
    plans = validar_planes_respaldo(data.get("planes", [])) if data["version"] == 2 else None
    plan_periods = data.get("periodos_planes", [])
    if not isinstance(plan_periods, list) or len(plan_periods) > 1000 or any(not isinstance(p, str) or not re.fullmatch(r"\d{6}", p) for p in plan_periods):
        raise ValueError("Períodos de planes inválidos.")
    with conexion() as conn:
        conn.execute("INSERT OR REPLACE INTO ajustes VALUES ('cursos', ?)", (json.dumps(courses, ensure_ascii=False),))
        conn.execute("DELETE FROM clasificacion")
        conn.executemany("INSERT OR REPLACE INTO clasificacion VALUES (?, ?, ?)", [(str(i["periodo"]), str(i["nrc"]), i["estado"]) for i in states])
        if plans is not None:
            conn.execute("DELETE FROM planes")
            for item in plans:
                pid = conn.execute("INSERT INTO planes (periodo,nombre) VALUES (?,?)", (item["periodo"], item["nombre"])).lastrowid
                conn.executemany("INSERT INTO plan_secciones VALUES (?,?,?)", [(pid, code, nrc) for code, nrc in item["secciones"].items()])
            for period in set(plan_periods) | {item["periodo"] for item in plans}:
                conn.execute("INSERT OR REPLACE INTO ajustes VALUES (?, '1')", (f"planes_iniciados:{period}",))


def guardar_editor(key, periodo, ids):
    changes = st.session_state.get(key, {}).get("edited_rows", {})
    previous_states = clasificaciones(periodo)
    updated = {}
    for index, row in changes.items():
        if isinstance(index, int) and 0 <= index < len(ids) and row.get("Clasificación") in ESTADOS:
            updated[ids[index]] = row["Clasificación"]
    if updated:
        guardar_estados(periodo, updated)
        pending = st.session_state.get("asignaciones_pendientes", [])
        for nrc, state in updated.items():
            if state == "Seleccionado" and previous_states.get(nrc) != "Seleccionado" and [periodo, nrc] not in pending:
                pending.append([periodo, nrc])
        st.session_state.asignaciones_pendientes = pending
        st.session_state.ultimo_guardado = ahora()


@st.dialog("¿En qué planes quieres esta sección?")
def elegir_planes_seccion(periodo, nrc):
    rows = consulta_guardada(periodo)["rows"]
    row = next((r for r in rows if str(r["NRC"]) == nrc), None)
    if row is None:
        st.info("Esta sección ya no está en la oferta consultada.")
    else:
        iniciar_planes(periodo)
        plans = planes_periodo(periodo)
        code = row["Código Curso"]
        st.write(f"**{row['Nombre Curso']}** · NRC {nrc} · Sección {row['Sección']}")
        labels = {plan["id"]: plan["nombre"] for plan in plans}
        assigned = [pid for pid in labels if contenido_plan(pid).get(code) == nrc]
        chosen = st.multiselect("Planes", list(labels), default=assigned, format_func=labels.get, key=f"destinos:{periodo}:{nrc}")
        replacements = [labels[pid] for pid in chosen if contenido_plan(pid).get(code) not in (None, nrc)]
        if replacements:
            st.warning("Se reemplazará la otra sección de este curso en: " + ", ".join(replacements))
        proposals, conflicts = {}, []
        snapshot = consulta_guardada(periodo)
        for pid in chosen:
            choices = contenido_plan(pid)
            choices[code] = nrc
            proposals[pid] = choices
            conflicts.extend(f"{labels[pid]}: {message}" for message in choques_plan(choices, snapshot))
        for message in conflicts:
            st.error(message)
        if st.button("Agregar a los planes", type="primary", disabled=not chosen or bool(conflicts)):
            try:
                for pid, choices in proposals.items():
                    guardar_plan(pid, choices)
            except ValueError as exc:
                st.error(str(exc))
            else:
                st.session_state.asignaciones_pendientes = st.session_state.asignaciones_pendientes[1:]
                st.rerun()
    if st.button("Dejar seleccionada sin asignar ahora"):
        st.session_state.asignaciones_pendientes = st.session_state.asignaciones_pendientes[1:]
        st.rerun()


def filas_plan(plan_id, base):
    available = {(str(row["Código Curso"]), str(row["NRC"])): row for row in base.to_dict("records")}
    rows = []
    for code, nrc in contenido_plan(plan_id).items():
        source = available.get((code, nrc))
        if source is not None:
            rows.append({**source, "Situación": "Seleccionado" if source["Clasificación"] == "Seleccionado" else "Ya no está marcado como Seleccionado"})
        else:
            empty = {col: None for col in COLUMNAS}
            rows.append({**empty, "Código Curso": code, "NRC": nrc, "Nombre Curso": "Sin información en la consulta actual",
                         "Clasificación": "No disponible", "Situación": "No aparece en la oferta actual o se quitó el curso de la base"})
    return pd.DataFrame(rows, columns=COLUMNAS + ["Clasificación", "Situación"])


def aplicar_diseno():
    st.html("""<style>
    .block-container{max-width:1760px;padding-top:2rem;padding-bottom:3rem}
    .semester-hero{background:linear-gradient(120deg,#12213d,#293a69 68%,#50418c);border-radius:22px;
      padding:28px 32px;margin:0 0 24px;color:#f6f8ff;box-shadow:0 12px 35px #0b14351a}
    .semester-hero .eyebrow{font-size:11px;letter-spacing:2px;color:#bfcdf8;font-weight:700}
    .semester-hero h1{color:#fff;font-size:32px;line-height:1.2;padding:9px 0;margin:0}
    .semester-hero p{color:#dae3fa;margin:5px 0 0;font-size:15px}
    [data-testid=stMetric]{border:1px solid #8090b52b;border-radius:16px;padding:16px 20px;
      background:var(--secondary-background-color,transparent)}
    [data-testid=stMetricLabel]{opacity:.8}
    div[data-baseweb=tab-list]{gap:12px;border-bottom:1px solid #8090b52b;margin:16px 0 24px}
    button[data-baseweb=tab]{padding:12px 20px;border-radius:12px 12px 0 0;font-weight:600}
    button[data-baseweb=tab][aria-selected=true]{background:#7488ff18;color:#7185f7}
    [data-testid=stBaseButton-primary]{background:#5d68d9;border-color:#5d68d9;border-radius:10px}
    [data-testid=stBaseButton-primary]:hover{background:#4a55c4;border-color:#4a55c4}
    [data-testid=stVerticalBlockBorderWrapper]{border-radius:16px}
    [data-testid=stSidebar] [data-testid=stExpander]{border-radius:12px}
    </style>""")


def cambiar_eleccion_plan(widget_key, plan_id, code):
    choices = contenido_plan(plan_id)
    value = st.session_state.get(widget_key, "")
    if value:
        choices[code] = value
    else:
        choices.pop(code, None)
    try:
        guardar_plan(plan_id, choices)
        st.session_state[f"guardado_plan:{plan_id}"] = ahora()
    except ValueError as exc:
        st.session_state[widget_key] = contenido_plan(plan_id).get(code, "")
        st.session_state.error_plan = str(exc)


def minutos_calendario(value):
    value = limpiar(value).replace(":", "")
    if not value.isdigit() or len(value) not in [3, 4]:
        return None
    value = value.zfill(4)
    h, m = int(value[:2]), int(value[2:])
    return h * 60 + m if 0 <= h <= 24 and 0 <= m < 60 and (h < 24 or m == 0) else None


def fecha_calendario(value):
    try:
        return date.fromisoformat(str(value)[:10])
    except (ValueError, TypeError):
        return None


def semanas_plan(frame, schedules, periodo):
    starts, ends = [], []
    for nrc in frame["NRC"].astype(str):
        for item in schedules.get(nrc, []):
            start, end = fecha_calendario(item.get("date_ini")), fecha_calendario(item.get("date_fin"))
            if start and end and start <= end:
                starts.append(start)
                ends.append(end)
    if starts:
        first, last = min(starts), max(ends)
    else:
        # Solo se usa como referencia mientras se cargan las fechas de la fuente.
        year = int(periodo[:4])
        first = date(year, 1, 25) if periodo[4:] == "10" else date(year, 8, 1)
        last = first
    first -= timedelta(days=first.weekday())
    last -= timedelta(days=last.weekday())
    return [first + timedelta(weeks=i) for i in range(min(105, (last-first).days // 7 + 1))]


def encuentros_semana(frame, schedules, week):
    events, issues, reference, seen = [], [], False, set()
    day_numbers = {normalizar(label): index for index, label in enumerate(DIAS.values())}

    def add(row, day, start, end, first=None, last=None):
        if start is None or end is None or start >= end:
            issues.append(f"{row['Código Curso']} · NRC {row['NRC']}: hora sin publicar o no interpretable.")
            return
        actual_date = week + timedelta(days=day)
        if first and last and not first <= actual_date <= last:
            return
        identity = (str(row["Código Curso"]), str(row["NRC"]), day, start, end)
        if identity in seen:
            return
        seen.add(identity)
        events.append({"code": str(row["Código Curso"]), "nrc": str(row["NRC"]), "name": str(row["Nombre Curso"]),
                       "section": str(row["Sección"]), "day": day, "start": start, "end": end})

    for row in frame.to_dict("records"):
        raw = schedules.get(str(row["NRC"]))
        if raw is not None:
            if not raw:
                issues.append(f"{row['Código Curso']} · NRC {row['NRC']}: sin encuentros publicados.")
            for item in raw:
                first, last = fecha_calendario(item.get("date_ini")), fecha_calendario(item.get("date_fin"))
                if not first or not last:
                    reference = True
                days = [i for i, key in enumerate(DIAS) if item.get(key)]
                if not days:
                    issues.append(f"{row['Código Curso']} · NRC {row['NRC']}: día sin publicar.")
                for day in days:
                    add(row, day, minutos_calendario(item.get("time_ini")), minutos_calendario(item.get("time_fin")), first, last)
        else:
            reference = True
            days = str(row.get("Días") or "").splitlines()
            hours = str(row.get("Horas") or "").splitlines()
            if len(days) != len(hours) or not days:
                issues.append(f"{row['Código Curso']} · NRC {row['NRC']}: falta el horario completo.")
                continue
            for day_line, hour_line in zip(days, hours):
                times = re.findall(r"\b\d{1,2}:\d{2}\b", hour_line)
                if len(times) != 2:
                    issues.append(f"{row['Código Curso']} · NRC {row['NRC']}: hora sin publicar.")
                    continue
                for label in day_line.split(","):
                    day = day_numbers.get(normalizar(label))
                    if day is not None:
                        add(row, day, minutos_calendario(times[0]), minutos_calendario(times[1]))
    return events, list(dict.fromkeys(issues)), reference


def distribuir_bloques(events):
    result = []
    for day in range(7):
        blocks = sorted((dict(item) for item in events if item["day"] == day), key=lambda item: (item["start"], item["end"], item["code"]))
        group, end = [], -1

        def pack(items):
            lane_ends = []
            for item in items:
                lane = next((i for i, until in enumerate(lane_ends) if until <= item["start"]), len(lane_ends))
                if lane == len(lane_ends):
                    lane_ends.append(item["end"])
                else:
                    lane_ends[lane] = item["end"]
                item["lane"] = lane
            for item in items:
                item["lanes"] = len(lane_ends)
            result.extend(items)

        for item in blocks:
            if group and item["start"] >= end:
                pack(group)
                group = []
            group.append(item)
            end = max(end, item["end"]) if len(group) > 1 else item["end"]
        if group:
            pack(group)
    return result


def encuentros_generales(frame, schedules):
    events, issues, seen = [], [], set()
    for row in frame.to_dict("records"):
        one = pd.DataFrame([row])
        raw = schedules.get(str(row["NRC"]))
        # Las fechas no filtran el visor general: reunimos todos los encuentros.
        generic = {str(row["NRC"]): [{**item, "date_ini": None, "date_fin": None} for item in raw]} if raw is not None else {}
        found, missing, _ = encuentros_semana(one, generic, date(2027, 1, 25))
        issues.extend(missing)
        cycle = str(row["Parte de Periodo"]).split(" — ")[0].strip().upper()
        for event in found:
            identity = (event["nrc"], event["day"], event["start"], event["end"])
            if identity not in seen:
                events.append({**event, "cycle": cycle})
                seen.add(identity)
    return events, list(dict.fromkeys(issues))


def distribuir_ciclos(events):
    result = []
    for day in range(7):
        items = sorted((dict(e) for e in events if e["day"] == day), key=lambda e: (e["start"], e["end"]))
        group, end = [], -1
        def pack(group):
            lanes = []
            for item in group:
                halves = {0} if item.get("cycle") == "8A" else {1} if item.get("cycle") == "8B" else {0, 1}
                lane = next((i for i, peers in enumerate(lanes) if not any(p["end"] > item["start"] and halves & h for p, h in peers)), len(lanes))
                if lane == len(lanes):
                    lanes.append([])
                lanes[lane].append((item, halves))
                item["lane"] = lane
            for item in group:
                item["lanes"] = len(lanes)
                result.append(item)
        for item in items:
            if group and item["start"] >= end:
                pack(group)
                group = []
            group.append(item)
            end = max(p["end"] for p in group)
        if group:
            pack(group)
    return result


def detalles_horario(frame):
    out = ['<style>dialog{background:#16223b;color:#eef3ff;border:1px solid #516689;border-radius:18px;padding:24px;max-width:min(640px,85vw);max-height:80vh;overflow:auto;font:14px Arial}dialog::backdrop{background:#0009}dialog dt{font-weight:bold;color:#aabff1;margin-top:14px}dialog dd{margin:5px 0;white-space:pre-wrap}dialog button{padding:8px 18px;background:#5366cb;border:0;border-radius:8px;color:white;cursor:pointer}</style>']
    for row in frame.to_dict("records"):
        nrc = escape(str(row["NRC"]), quote=True)
        out.append(f'<dialog data-details="{nrc}"><h2>{escape(str(row["Nombre Curso"]))}</h2><button type="button" data-close>Cerrar</button><dl>')
        for col in COLUMNAS:
            out.append(f'<dt>{escape(col)}</dt><dd>{escape(str(row.get(col, "")))}</dd>')
        out.append('</dl></dialog>')
    return "".join(out)


@st.cache_resource
def componente_visor():
    return st.components.v2.component("uniandes_horario_detalles", js="""
    export default function({data,parentElement}) {
        const root=document.createElement('div');
        root.innerHTML=data;
        parentElement.replaceChildren(root);
        root.querySelectorAll('[data-nrc]').forEach(button => {
            button.onclick=()=>{
                const dialog=Array.from(root.querySelectorAll('dialog')).find(d=>d.dataset.details===button.dataset.nrc);
                if(dialog) dialog.showModal();
            };
        });
        root.querySelectorAll('[data-close]').forEach(button=>button.onclick=()=>button.closest('dialog').close());
        return ()=>root.remove();
    }
    """)


def visor_interactivo(html, plan_id):
    componente_visor()(data=html, key=f"visor_general:{plan_id}")


def html_horario(events, week):
    if not events:
        return ""
    blocks = distribuir_ciclos(events)
    first, last = 360, 1230
    height, scale = 870, 1
    days = 5
    grid = "52px repeat(5,minmax(0,1fr))"
    colors = ["#87a8ff", "#63dbc5", "#d3a5ff", "#ffba7b", "#ff99c5", "#e9d779", "#7cd6fa"]
    codes = sorted({item["code"] for item in blocks})
    palette = {code: colors[int(hashlib.sha256(code.encode()).hexdigest()[:8], 16) % len(colors)] for code in codes}
    hm = lambda value: f"{value//60:02d}:{value%60:02d}"
    out = ["""<style>
    .week-card{background:#111a2e;border:1px solid #3b4b6a;border-radius:18px;overflow:hidden;color:#eaf0ff;font:12px Arial,sans-serif}
    .week-scroll{overflow:visible;width:100%}
    .week-head{display:grid;position:relative;z-index:4;background:#1b2943;border-bottom:1px solid #3b4b6a}
    .week-head>div{padding:12px 8px;text-align:center;border-right:1px solid #3b4b6a;font-weight:700}
    .week-head small{display:block;font-weight:400;color:#b7c7e8;margin-top:4px}
    .week-body{display:grid}.week-axis{position:relative;background:#142039;color:#a9badb}
    .week-axis span{position:absolute;right:8px;font-size:11px}
    .week-day{min-width:0;position:relative;border-left:1px solid #2b3b58;
      background:repeating-linear-gradient(to bottom,transparent 0,transparent 29px,#64748b18 29px,#64748b18 30px,transparent 30px,transparent 59px,#64748b3b 59px,#64748b3b 60px)}
    .week-event{cursor:pointer;text-align:left;font-family:inherit;border:0;position:absolute;box-sizing:border-box;border-left:3px solid;border-radius:7px;padding:5px 6px;overflow:hidden;z-index:2}
    .week-event:hover{filter:brightness(1.3)}.week-event:focus-visible{outline:2px solid white}.week-event strong{display:block;font-size:clamp(9px,1vw,12px);white-space:normal;overflow-wrap:anywhere;line-height:1.15}
    .week-event span{display:block;font-size:11px;margin-top:2px;white-space:nowrap}
    .week-event small{display:block;font-size:10px;margin-top:3px;color:#d1dcf4;white-space:nowrap}
    .week-legend{display:flex;gap:10px;flex-wrap:wrap;padding:12px 14px;background:#142039;border-top:1px solid #3b4b6a}
    .week-legend span{border-radius:20px;padding:5px 9px;font-size:11px;font-weight:700}
    </style><div class="week-card"><div class="week-scroll">"""]
    out.append(f'<div class="week-head" style="grid-template-columns:{grid}"><div>Hora</div>')
    for day in range(days):
        out.append(f'<div>{list(DIAS.values())[day]}<small>1.er ciclo │ 2.º ciclo</small></div>')
    out.append(f'</div><div class="week-body" style="grid-template-columns:{grid};height:{height}px"><div class="week-axis">')
    for minute in list(range(first, last, 60)) + [last]:
        out.append(f'<span style="top:{min(height-14,(minute-first)*scale+3)}px">{hm(minute)}</span>')
    out.append('</div>')
    for day in range(days):
        out.append('<div class="week-day">')
        for item in blocks:
            if item["day"] != day or item["end"] <= first or item["start"] >= last:
                continue
            color, lanes = palette[item["code"]], item["lanes"]
            cycle = item.get("cycle", "1")
            fraction = 1 if cycle not in ("8A", "8B") else .5
            offset = .5 if cycle == "8B" else 0
            title = escape(f"{item['code']} · NRC {item['nrc']} · Sección {item['section']} · {item['name']} · {hm(item['start'])}–{hm(item['end'])}", quote=True)
            out.append(f'<button type="button" class="week-event" data-nrc="{escape(item["nrc"], quote=True)}" title="{title}" style="top:{(max(first,item["start"])-first)*scale}px;'
                       f'height:{max(12,(min(last,item["end"])-max(first,item["start"]))*scale-3)}px;left:calc({(item["lane"]+offset)*100/lanes}% + 4px);'
                       f'width:calc({fraction*100/lanes}% - 8px);background:{color}25;border-color:{color};color:#f4f7ff">'
                       f'<strong>{escape(item["name"])}</strong><span>NRC {escape(item["nrc"])}</span>'
                       f'<small>{hm(item["start"])}–{hm(item["end"])}</small></button>')
        out.append('</div>')
    out.append('</div></div><div class="week-legend">')
    for code in codes:
        color = palette[code]
        out.append(f'<span style="background:{color}22;color:{color}">{escape(next(item["name"] for item in blocks if item["code"] == code))}</span>')
    out.append('</div></div>')
    return "".join(out)


def mostrar_horario(plan_id, periodo, frame, schedules):
    st.subheader("Horario general")
    if frame.empty:
        st.info("Elige una sección en el panel del plan para verla aquí. El horario se actualiza al instante.")
        return
    events, issues = encuentros_generales(frame, schedules)
    week = None
    st.caption("Primer ciclo: mitad izquierda · Segundo ciclo: mitad derecha · Semestre completo: ancho completo. Pulsa una clase para ver sus detalles.")
    if events:
        visor_interactivo(html_horario(events, week) + detalles_horario(frame), plan_id)
        outside = [item for item in events if item["day"] >= 5 or item["start"] < 360 or item["end"] > 1230]
        if outside:
            st.warning("Hay encuentros fuera de lunes a viernes de 6:00 a 20:30. Consulta sus horas en el detalle del plan.")
        if any(item["lanes"] > 1 for item in distribuir_ciclos(events)):
            st.caption("Los encuentros que coinciden en horario se muestran uno al lado del otro.")
    else:
        st.info("No hay encuentros publicados para este plan.")
    if issues:
        with st.expander("Encuentros que no se pudieron dibujar"):
            for issue in issues:
                st.write(issue)


def mostrar_planes(periodo, base, saved=None):
    saved = saved or consulta_guardada(periodo)
    iniciar_planes(periodo)
    plans = planes_periodo(periodo)
    selected = base[base["Clasificación"] == "Seleccionado"].copy()
    st.subheader("Diseña tus planes")
    st.caption("Una sección por curso en cada plan. Puedes compartir la misma sección entre varios planes. Las elecciones se guardan automáticamente.")
    notice = st.session_state.pop("aviso_planes", None)
    if notice:
        st.success(notice)
    error = st.session_state.pop("error_plan", None)
    if error:
        st.error(error)
    with st.expander("＋ Crear otro plan", expanded=not plans):
        with st.form(f"crear_plan:{periodo}", clear_on_submit=True):
            a, b = st.columns([3, 1])
            name = a.text_input("Nombre del nuevo plan", placeholder=nombre_siguiente_plan(plans), max_chars=60)
            create = b.form_submit_button("Crear plan", use_container_width=True)
    active_key = f"plan_activo:{periodo}"
    if create:
        try:
            pid = crear_plan(periodo, name or nombre_siguiente_plan(plans))
            st.session_state[active_key] = pid
            st.session_state.aviso_planes = "Plan creado y guardado."
            st.rerun()
        except ValueError as exc:
            st.error(str(exc))
    if not plans:
        st.info("Crea un plan para empezar a repartir tus secciones seleccionadas.")
        return
    ids = [item["id"] for item in plans]
    labels = {item["id"]: item["nombre"] for item in plans}
    if st.session_state.get(active_key) not in ids:
        st.session_state[active_key] = ids[0]
    pid = st.selectbox("Plan a editar", ids, format_func=labels.get, key=active_key)
    current = contenido_plan(pid)
    selected_by_course = {code: group for code, group in selected.groupby("Código Curso", sort=True)}
    all_codes = sorted(set(selected_by_course) | set(current))
    frame = filas_plan(pid, base)
    controls = st.expander("Editar las secciones del plan", expanded=False)
    calendar = st.container()
    with controls:
        with st.container(border=True):
            st.subheader(labels[pid])
            st.caption("Elige una sección o Sin incluir. No necesitas pulsar Guardar.")
            if not all_codes:
                st.info("Marca secciones como Seleccionado en Lista general para repartirlas aquí.")
            for code in all_codes:
                options = selected_by_course[code].to_dict("records") if code in selected_by_course else []
                by_nrc = {str(row["NRC"]): row for row in options}
                previous = current.get(code, "")
                nrcs = [""] + list(by_nrc)
                if previous and previous not in nrcs:
                    nrcs.append(previous)

                def label(nrc, rows=by_nrc, current_nrc=previous):
                    if nrc == "":
                        return "Sin incluir"
                    row = rows.get(nrc)
                    if row is None:
                        return f"NRC {current_nrc} — elección guardada, revisar disponibilidad"
                    return f"Sección {row['Sección']} · NRC {nrc}"

                fingerprint = hashlib.sha256(json.dumps([nrcs, previous]).encode()).hexdigest()[:10]
                key = f"eleccion_plan:{pid}:{code}:{fingerprint}"
                st.selectbox(code, nrcs, index=nrcs.index(previous) if previous in nrcs else 0,
                             format_func=label, key=key, on_change=cambiar_eleccion_plan, args=(key, pid, code))
                if options:
                    st.caption(options[0]["Nombre Curso"])
            last_saved = st.session_state.get(f"guardado_plan:{pid}")
            st.caption(f"Cambios guardados · {last_saved}" if last_saved else "Tus elecciones se conservan al cerrar la app.")
        if not frame.empty:
            st.download_button("Descargar este plan (CSV)", frame.to_csv(index=False).encode("utf-8-sig"),
                               f"{periodo}_{labels[pid]}.csv", "text/csv", key=f"csv_plan:{pid}", use_container_width=True)
    with calendar:
        mostrar_horario(pid, periodo, frame, saved.get("schedules", {}))
        if not frame.empty:
            credits = pd.to_numeric(frame["Créditos"], errors="coerce")
            info = f"{len(frame)} cursos en este plan"
            if credits.notna().all():
                info += f" · {credits.sum():g} créditos"
            st.caption(info + " · Ambos ciclos se muestran juntos.")
    if not frame.empty:
        if not frame["Situación"].eq("Seleccionado").all():
            st.warning("Hay elecciones guardadas que ya no están Seleccionadas o no aparecen en la consulta actual. Puedes sustituirlas o quitarlas; no se borran solas.")
        with st.expander("Detalle de las secciones de este plan"):
            st.dataframe(frame[["Código Curso", "Nombre Curso", "NRC", "Sección", "Días", "Horas", "Profesores", "Situación"]],
                         hide_index=True, width="stretch", height=min(450, 38 + len(frame) * 35))
    memberships = {}
    for plan in plans:
        for code, nrc in contenido_plan(plan["id"]).items():
            memberships.setdefault((code, nrc), []).append(plan["nombre"])
    selected.insert(0, "Planes", [", ".join(memberships.get((str(row["Código Curso"]), str(row["NRC"])), [])) or "Sin asignar"
                                 for _, row in selected.iterrows()])
    with st.expander(f"Secciones Seleccionadas en tu base ({len(selected)})", expanded=selected.empty):
        if selected.empty:
            st.info("Ve a Lista general y cambia la clasificación de las secciones que quieras usar a Seleccionado.")
        else:
            st.dataframe(selected[["Planes", "Código Curso", "Nombre Curso", "NRC", "Sección", "Días", "Horas", "Profesores"]],
                         hide_index=True, width="stretch", height=min(450, 38 + len(selected) * 35))
    with st.expander("Comparar todos los planes"):
        all_frames = []
        for item in plans:
            df = filas_plan(item["id"], base)
            if not df.empty:
                df.insert(0, "Plan", item["nombre"])
                all_frames.append(df)
        if all_frames:
            summary = pd.concat(all_frames, ignore_index=True)
            st.dataframe(summary[["Plan", "Código Curso", "NRC", "Sección", "Días", "Horas", "Situación"]], hide_index=True, width="stretch")
            st.download_button("Descargar todos los planes (CSV)", summary.to_csv(index=False).encode("utf-8-sig"),
                               f"planes_{periodo}.csv", "text/csv", key=f"csv_planes:{periodo}")
        else:
            st.write("No hay secciones asignadas a los planes.")
    with st.expander("Administrar este plan"):
        with st.form(f"nombre_plan:{pid}"):
            renamed = st.text_input("Nuevo nombre", value=labels[pid], max_chars=60)
            rename = st.form_submit_button("Renombrar plan")
        if rename:
            try:
                renombrar_plan(pid, renamed)
                st.session_state.aviso_planes = "Nombre del plan actualizado."
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))
        if st.button(f"Eliminar {labels[pid]}", key=f"eliminar_plan:{pid}"):
            eliminar_plan(pid)
            st.session_state.pop(active_key, None)
            st.session_state.aviso_planes = "Plan eliminado. Tus clasificaciones se conservan."
            st.rerun()


@st.fragment(run_every=INTERVALO)
def mostrar_base(periodo):
    courses = ajuste("cursos", [])
    saved = consulta_guardada(periodo)
    if st.session_state.get("actualizar", True) or saved["catalog"] != firma_catalogo(courses) or saved.get("schedule_version") != 1 or time.time() - saved["checked_at"] >= INTERVALO:
        with st.spinner("Actualizando la oferta, los cupos y los requisitos…"):
            saved = actualizar_base(periodo, courses, saved)
        st.session_state.actualizar = False
    if saved.get("initial"):
        st.warning("Se está mostrando la copia inicial del Excel para los datos que no se pudieron actualizar.")
    if saved["errors"]:
        st.warning("La actualización fue parcial. Se conservaron los datos anteriores donde fue posible.")
        with st.expander(f"Consultas pendientes ({len(saved['errors'])})"):
            st.write("\n\n".join(saved["errors"]))
    st.caption(f"Actualización automática cada 5 minutos mientras la app está abierta. Último intento: {ahora(saved['checked_at'])}. "
               + (f"Última consulta completa: {ahora(saved['complete_at'])}." if saved.get("complete_at") else "Todavía no hay una consulta completa de la fuente."))
    records = saved["rows"]
    states = clasificaciones(periodo)
    df = pd.DataFrame(records, columns=COLUMNAS)
    df["Clasificación"] = df["NRC"].map(lambda nrc: states.get(str(nrc), "Opción"))
    for col in ["Créditos", "Cupos"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    a, b, c = st.columns(3)
    a.metric("Secciones", len(df))
    b.metric("Seleccionadas", int(df["Clasificación"].eq("Seleccionado").sum()))
    c.metric("Descartadas", int(df["Clasificación"].eq("Descartado").sum()))
    tab_options = {"key": f"vistas:{periodo}", "on_change": "rerun"} if "key" in inspect.signature(st.tabs).parameters else {}
    lista, planes = st.tabs(["Lista general", "Planes y horario"], **tab_options)
    with lista:
        mostrar_lista(periodo, df, saved, courses)
    with planes:
        mostrar_planes(periodo, df, saved)
    pending = st.session_state.get("asignaciones_pendientes", [])
    if pending:
        elegir_planes_seccion(*pending[0])


def mostrar_lista(periodo, df, saved, courses):
    left, right = st.columns([2, 1])
    search = left.text_input("Buscar curso", key=f"buscar:{periodo}", placeholder="Código o nombre del curso…")
    classifications = right.multiselect("Clasificación", ESTADOS, default=ESTADOS, key=f"estados:{periodo}")
    left, right = st.columns(2)
    groups = sorted({item["group"] for item in courses})
    if st.session_state.get(f"grupos:{periodo}", "Todos") not in ["Todos"] + groups:
        st.session_state[f"grupos:{periodo}"] = "Todos"
    group = left.selectbox("Bolsa / grupo", ["Todos"] + groups, key=f"grupos:{periodo}")
    if f"filtro_cursos:{periodo}" in st.session_state:
        available = {item["code"] for item in courses}
        st.session_state[f"filtro_cursos:{periodo}"] = [code for code in st.session_state[f"filtro_cursos:{periodo}"] if code in available]
    codes = right.multiselect("Cursos (vacío = todos)", [item["code"] for item in courses], key=f"filtro_cursos:{periodo}")
    visible = df[df["Clasificación"].isin(classifications)].copy()
    if group != "Todos":
        visible = visible[visible["Código Curso"].isin([item["code"] for item in courses if item["group"] == group])]
    if codes:
        visible = visible[visible["Código Curso"].isin(codes)]
    words = normalizar(search).split()
    if words and not visible.empty:
        text = visible[["Código Curso", "Nombre Curso"]].fillna("").astype(str).agg(" ".join, axis=1).map(normalizar)
        visible = visible[text.map(lambda value: all(word in value for word in words))]
    visible = visible.reset_index(drop=True)
    ids = visible["NRC"].astype(str).tolist()
    signature = hashlib.sha256(json.dumps([periodo, ids, saved["checked_at"], classifications, group, codes, search]).encode()).hexdigest()[:16]
    key = "tabla:" + signature
    st.caption(f"{len(visible)} secciones visibles. Cambia Clasificación con el desplegable de cada fila; se guarda automáticamente. "
               "Haz doble clic en una celda de texto largo para leerla completa.")
    config = {"Clasificación": st.column_config.SelectboxColumn("Clasificación", options=ESTADOS, required=True, width="medium"),
              "Nombre Curso": st.column_config.TextColumn(width="large"), "Profesores": st.column_config.TextColumn(width="large"),
              "Créditos": st.column_config.NumberColumn(format="%g"), "Cupos": st.column_config.NumberColumn(format="%d")}
    st.data_editor(visible, key=key, hide_index=True, num_rows="fixed", disabled=COLUMNAS,
                   column_order=["Clasificación"] + COLUMNAS, column_config=config, width="stretch",
                   height=min(650, max(115, 38 + 35 * len(visible))),
                   on_change=guardar_editor, args=(key, periodo, ids))
    if st.session_state.get("ultimo_guardado"):
        st.caption("Clasificación guardada: " + st.session_state.ultimo_guardado)
    if visible.empty:
        st.info("No hay secciones que cumplan los filtros.")
    st.download_button("Descargar tabla visible (CSV para Excel)", visible.to_csv(index=False).encode("utf-8-sig"),
                       f"oferta_{periodo}.csv", "text/csv")
    present = set(df["Código Curso"])
    missing = [item["code"] for item in courses if item["code"] not in present]
    if missing:
        st.info("Sin secciones para el período/ciclo elegido: " + ", ".join(missing))


def main():
    st.set_page_config(page_title="Mis cursos y planes · Uniandes", page_icon="📚", layout="wide")
    iniciar_bd()
    aplicar_diseno()
    st.html('<div class="semester-hero"><div class="eyebrow">PLANIFICADOR DE CURSOS · UNIANDES</div>'
            '<h1>Tu semestre, organizado</h1><p>Explora la oferta, elige tus secciones y compara tus planes en un solo lugar.</p></div>')
    try:
        terms = {str(row["term_desc"]): row.get("term_name", str(row["term_desc"])) for row in periodos()}
    except (requests.RequestException, ValueError):
        terms = {}
    saved_period = ajuste("periodo", PERIODO_INICIAL)
    terms.setdefault(saved_period, "PRIMER SEMESTRE 2027" if saved_period == PERIODO_INICIAL else saved_period)
    with st.expander("Gestionar cursos, período y respaldos", expanded=False):
        options = list(terms)
        period = st.selectbox("Período", options, index=options.index(saved_period), format_func=lambda v: f"{terms[v]} ({v})")
        if period != saved_period:
            with conexion() as conn:
                conn.execute("INSERT OR REPLACE INTO ajustes VALUES ('periodo', ?)", (period,))
            st.session_state.actualizar = True
        if st.button("Actualizar ahora", use_container_width=True):
            st.session_state.actualizar = True
        st.markdown("[Abrir oferta oficial](https://ofertadecursos.uniandes.edu.co/)")
        st.divider()
        st.subheader("Agregar curso por código")
        with st.form("agregar_curso", clear_on_submit=True):
            code_input = st.text_input("Código", placeholder="ISIS1511 o ISIS-1511")
            group = st.text_input("Bolsa / grupo (opcional)", placeholder="Contexto y Ciencia de Datos")
            cycle = st.selectbox("Ciclo", ["Todo el período", "Solo primer ciclo (8A)", "Solo segundo ciclo (8B)"])
            added = st.form_submit_button("Agregar curso", type="primary", use_container_width=True)
        if added:
            try:
                code = codigo_curso(code_input)
                courses = ajuste("cursos", [])
                if any(item["code"] == code for item in courses):
                    st.info("Este curso ya está en tu lista.")
                elif len(courses) >= 200:
                    st.warning("La lista permite hasta 200 cursos.")
                else:
                    parts = [] if cycle == "Todo el período" else ["8A" if "primer" in cycle else "8B"]
                    item = {"code": code, "group": group.strip()[:120] or "Sin grupo", "ptrms": parts}
                    guardar_cursos(validar_cursos(courses + [item]))
                    st.session_state.actualizar = True
                    st.success(f"{code} guardado. Consultando sus secciones…")
            except (ValueError, TypeError, KeyError) as exc:
                st.error(str(exc))
        courses = ajuste("cursos", [])
        with st.expander(f"Cursos guardados ({len(courses)})"):
            for item in courses:
                cycle = " · " + ", ".join(item["ptrms"]) if item["ptrms"] else ""
                st.write(f"{item['code']}{cycle} — {item['group']}")
            removed = st.multiselect("Quitar cursos de mi lista", [item["code"] for item in courses], key="quitar_cursos")
            if st.button("Quitar cursos elegidos", disabled=not removed):
                guardar_cursos([item for item in courses if item["code"] not in removed])
                st.session_state.actualizar = True
                st.session_state.pop("quitar_cursos", None)
                st.rerun()
        st.divider()
        st.subheader("Respaldo")
        st.caption("Cursos, clasificaciones y planes se conservan en esta instalación. Descarga un respaldo para trasladarlos o recuperarlos.")
        st.download_button("Descargar cursos, clasificaciones y planes", respaldo(), "mi_base_uniandes.json", "application/json")
        uploaded = st.file_uploader("Recuperar respaldo", type="json")
        if st.button("Restaurar respaldo", disabled=uploaded is None):
            try:
                if uploaded.size > 2_000_000:
                    raise ValueError("El respaldo supera 2 MB.")
                restaurar_respaldo(uploaded.getvalue())
                st.session_state.actualizar = True
                st.rerun()
            except (ValueError, TypeError, KeyError, UnicodeError) as exc:
                st.error(f"No se pudo recuperar el respaldo: {exc}")
    mostrar_base(period)


if __name__ == "__main__":
    main()
