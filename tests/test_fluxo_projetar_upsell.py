# -*- coding: utf-8 -*-
u"""A forma do fluxo `projetar-upsell`.

A skill `projetar-micro-saas` é escrita para um agente conversando com o dono. Aqui ela vira 13
passos, cada um com `saida_esperada` própria. O ganho não é organização: é que a pesquisa de horas
retoma no passo que caiu em vez de recomeçar, as CHECAGENS numeradas viram comando que reroda o
passo com o motivo dentro do prompt, e o motor já espera o limite de conta sozinho.

Este arquivo fixa as decisões do desenho que o JSON carrega, para nenhuma delas se perder numa
edição distraída: quais passos param para perguntar ao dono, qual deles trava quando a conferência
reprova duas vezes, e que os passos de vídeo pedem pausa entre os pedidos (o IP desta VPS leva 429
do YouTube a partir do segundo).
"""
import io
import json
import os
import tempfile
import unittest

os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())

from motor import config
from painel import dados as D

CAMINHO = os.path.join(config.FLUXOS_DIR, "projetar-upsell.json")

NOMES = [u"preparar", u"cabe-em-um-clique", u"confirmar-escopo", u"promessa-ao-resultado",
         u"normas", u"como-faz-hoje", u"referencia-tecnica", u"concorrentes-e-riscos",
         u"motor", u"complementos", u"concepcao", u"validar-com-o-dono", u"fechar",
         u"motor-json", u"montar-app", u"provar-app",
         u"copy-da-pagina", u"conformar-pagina-app"]


class TestAFormaDoFluxo(unittest.TestCase):
    def setUp(self):
        self.bruto = io.open(CAMINHO, encoding="utf-8").read()
        self.f = json.loads(self.bruto)
        self.p = self.f[u"passos"]

    def passo(self, nome):
        return [x for x in self.p if x[u"nome"] == nome][0]

    def test_os_passos_na_ordem(self):
        self.assertEqual([x[u"nome"] for x in self.p], NOMES)

    def test_so_o_confirmar_escopo_e_condicionado(self):
        self.assertEqual([x[u"nome"] for x in self.p if u"condicao" in x], [u"confirmar-escopo"])

    def test_o_confirmar_escopo_olha_o_filtro(self):
        u"""O condicao_ok lê UM booleano de UM json, então o campo é "reprovou" e não "passou": a
        condição verdadeira RODA o passo, e o passo só roda quando o filtro reprovou."""
        c = self.passo(u"confirmar-escopo")[u"condicao"]
        self.assertEqual(c[u"arquivo"], u"Upsell/filtro.json")
        self.assertEqual(c[u"campo"], u"reprovou")

    def test_o_passo_que_escreve_o_filtro_vem_antes_do_que_o_le(self):
        self.assertLess(NOMES.index(u"cabe-em-um-clique"), NOMES.index(u"confirmar-escopo"))
        self.assertIn(u"Upsell/filtro.json", self.passo(u"cabe-em-um-clique")[u"saida_esperada"])

    def test_os_dois_passos_humano_sao_o_confirmar_e_o_validar(self):
        self.assertEqual([x[u"nome"] for x in self.p if x[u"tipo"] == u"humano"],
                         [u"confirmar-escopo", u"validar-com-o-dono"])

    def test_todo_passo_humano_tem_pergunta(self):
        for x in self.p:
            if x[u"tipo"] == u"humano":
                self.assertTrue(x.get(u"pergunta"), x[u"nome"])

    def test_todo_passo_claude_tem_saida_esperada(self):
        for x in self.p:
            if x[u"tipo"] == u"claude":
                self.assertTrue(x.get(u"saida_esperada"), x[u"nome"])

    def test_os_passos_que_conferem(self):
        self.assertEqual([x[u"nome"] for x in self.p if u"conferir" in x],
                         [u"cabe-em-um-clique", u"referencia-tecnica", u"motor", u"complementos",
                          u"concepcao", u"motor-json"])

    def test_o_passo_do_filtro_confere_o_json_que_escreve(self):
        u"""Sem conferência, um filtro.json com ```json em volta faz o condicao_ok devolver falso e
        o passo que pergunta ao dono ser pulado em silêncio."""
        p = self.passo(u"cabe-em-um-clique")
        self.assertEqual(p[u"conferir"][2], u"filtro")
        self.assertTrue(p.get(u"conferir_trava"),
                        u"gate quebrado e fluxo seguindo é o anti-objetivo 1 da spec")

    def test_o_conferir_chama_o_modo_do_proprio_passo(self):
        for nome in (u"referencia-tecnica", u"motor", u"complementos", u"concepcao"):
            cmd = self.passo(nome)[u"conferir"]
            self.assertEqual(cmd[0], u"python3")
            self.assertIn(u"conferir_upsell.py", cmd[1])
            self.assertEqual(cmd[2], nome)
            self.assertEqual(cmd[3], u"{oferta_dir}")

    def test_so_dois_passos_travam(self):
        u"""A decisão do operador de 28/09/2026 é que a conferência não derruba o ticket. As duas
        exceções são os passos onde seguir é pior que parar: o portão que decide se o dono é
        perguntado, e o conteúdo sem fonte dentro do motor."""
        self.assertEqual([x[u"nome"] for x in self.p if x.get(u"conferir_trava")],
                         [u"cabe-em-um-clique", u"referencia-tecnica"])

    def test_toda_saida_esperada_e_caminho_relativo_dentro_de_upsell(self):
        for x in self.p:
            for s in x.get(u"saida_esperada", []):
                self.assertFalse(s.startswith(u"/"), x[u"nome"] + u": " + s)
                self.assertTrue(s.startswith(u"Upsell/"), x[u"nome"] + u": " + s)

    def test_os_passos_que_reescrevem_o_mesmo_arquivo_cobram_saida_nova(self):
        u"""Quatro passos escrevem no pesquisa-dominio.md. Sem saida_nova, existir não prova que
        ESTE passo trabalhou: bastaria o arquivo do passo anterior estar lá."""
        for nome in (u"como-faz-hoje", u"referencia-tecnica", u"concorrentes-e-riscos"):
            self.assertTrue(self.passo(nome).get(u"saida_nova"), nome)

    def test_o_preambulo_manda_carregar_a_skill(self):
        self.assertIn(u"projetar-micro-saas", self.f[u"preambulo"])

    def test_o_preambulo_diz_que_nao_ha_fase_de_decisao(self):
        u"""Senão o agente procura o ranqueamento e a nota que a skill original tinha, e que o dono
        tirou do desenho em 09/11/2026."""
        self.assertIn(u"o dono", self.f[u"preambulo"].lower())
        self.assertIn(u"decisão", self.f[u"preambulo"].lower())

    def test_o_passo_de_video_pede_pausa_entre_os_pedidos(self):
        u"""Medido em 09/11/2026: o YouTube devolve 429 no segundo pedido a partir desta VPS."""
        self.assertIn(u"--sleep-requests", self.passo(u"como-faz-hoje")[u"prompt"])

    def test_o_passo_de_video_manda_declarar_o_que_nao_abriu(self):
        self.assertIn(u"não acessado", self.passo(u"como-faz-hoje")[u"prompt"])

    def test_o_arquivo_esta_no_formato_do_repositorio(self):
        self.assertEqual(self.bruto, json.dumps(self.f, ensure_ascii=False, indent=1) + u"\n")

    def test_o_fluxo_carrega_pelo_painel(self):
        self.assertEqual(len(D.fluxo(u"projetar-upsell")[u"passos"]), 18)

    def test_o_passo_de_copy_vem_depois_do_fechar_e_colado_no_conformador(self):
        u"""A copy precisa da concepção já fechada, e o conformador roda logo depois dela, sobre a
        página que ela acabou de escrever. Entre o `fechar` e a copy entraram os três passos que
        montam o app, que não mexem na página."""
        nomes = [x[u"nome"] for x in self.p]
        i = nomes.index(u"copy-da-pagina")
        self.assertGreater(i, nomes.index(u"fechar"))
        self.assertEqual(nomes[i + 1], u"conformar-pagina-app")

    def test_o_prompt_do_passo_de_copy_proibe_travessao_e_eco(self):
        p = self.passo(u"copy-da-pagina")[u"prompt"]
        self.assertIn(u"travess\u00e3o", p)
        self.assertIn(u"igual ao original", p)
        self.assertIn(u"aplicar_copy", p)

    def test_o_conformador_da_pagina_e_o_ultimo_passo(self):
        u"""Conformar e a ultima coisa que acontece: depois dele nada mais escreve na pagina."""
        self.assertEqual(self.p[-1][u"nome"], u"conformar-pagina-app")

    def test_nenhum_prompt_usa_resposta_de_passo_condicionado(self):
        u"""{respostas[confirmar-escopo]} chega LITERAL ao agente quando o passo 3 é pulado, que é o
        caso normal: o preencher devolve o próprio marcador quando a chave não existe, e o agente
        pode copiá-lo para dentro do documento que o dono vai ler."""
        condicionados = [x[u"nome"] for x in self.p if u"condicao" in x]
        for x in self.p:
            for nome in condicionados:
                self.assertNotIn(u"{respostas[%s]}" % nome, x.get(u"prompt") or u"", x[u"nome"])

    def test_o_arquivo_que_cada_passo_escreve_e_o_que_a_conferencia_procura(self):
        u"""O elo entre o fluxo e o script de conferência é o nome do arquivo, e nada o obrigava a
        bater: o passo da concepção escrevia CONCEPCAO.md e o script procurava CONCEPCAO-*.md, que
        não casa. A conferência reprovaria dizendo que falta o arquivo que o passo acabou de
        escrever, e no passo que trava isso pararia o ticket por engano."""
        import fnmatch
        from construcao import conferir_upsell as C
        for nome in (u"referencia-tecnica", u"motor", u"complementos", u"concepcao"):
            escritos = [s.split(u"/", 1)[1] for s in self.passo(nome)[u"saida_esperada"]]
            padrao = C.ARQUIVO[nome]
            self.assertTrue(any(fnmatch.fnmatch(x, padrao) for x in escritos),
                            u"o passo %s escreve %s, e a conferência procura %s"
                            % (nome, escritos, padrao))

    def test_o_fluxo_e_o_que_o_modulo_do_ticket_aponta(self):
        from construcao import upsell as U
        self.assertEqual(U.FLUXO, self.f[u"nome"])


class TestOsPassosDoApp(unittest.TestCase):
    u"""Os três passos que montam o app, logo depois de a concepção fechar.

    Antes deles o fluxo entregava a planta do app e parava: alguém copiava o esqueleto à mão,
    escrevia o `motor.json` à mão e rodava o `node` à mão. O `motor-json` escreve, o `montar-app`
    monta e o `provar-app` reprova o app que não passa nos próprios casos.
    """

    def setUp(self):
        self.f = json.loads(io.open(CAMINHO, encoding="utf-8").read())
        self.p = self.f[u"passos"]

    def passo(self, nome):
        return [x for x in self.p if x[u"nome"] == nome][0]

    def test_os_tres_passos_vem_logo_depois_do_fechar(self):
        nomes = [x[u"nome"] for x in self.p]
        i = nomes.index(u"fechar")
        self.assertEqual(nomes[i + 1:i + 4], [u"motor-json", u"montar-app", u"provar-app"])

    def test_o_prompt_do_motor_json_manda_usar_o_proposto_e_conferir_sozinho(self):
        p = self.passo(u"motor-json")[u"prompt"]
        self.assertIn(u"[PROPOSTO]", p)
        self.assertIn(u"motor_json.py", p)
        self.assertIn(u"esquema.json", p)

    def test_o_motor_json_sai_com_o_motor_e_os_casos(self):
        u"""Os casos do `motor.md` viram os casos do app: é o que o `provar-app` roda."""
        self.assertEqual(self.passo(u"motor-json")[u"saida_esperada"],
                         [u"Upsell/motor.json", u"Upsell/casos.json"])

    def test_montar_e_provar_sao_script_e_chamam_o_app_upsell(self):
        for nome in (u"montar-app", u"provar-app"):
            x = self.passo(nome)
            self.assertEqual(x[u"tipo"], u"script", nome)
            self.assertIn(u"{raiz}/construcao/app_upsell.py", x[u"cmd"], nome)
            self.assertIn(u"{oferta_dir}", x[u"cmd"], nome)

    def test_o_provar_app_nao_tenta_de_novo(self):
        u"""Rerodar o `node` não muda o resultado: o que falhou foi o motor, e quem o conserta é o
        `motor-json`. Tentar duas vezes só esconderia a falha atrás de uma espera."""
        self.assertEqual(self.passo(u"provar-app").get(u"tentativas"), 1)


if __name__ == "__main__":
    unittest.main()
