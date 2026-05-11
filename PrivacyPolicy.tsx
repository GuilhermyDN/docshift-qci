import { Helmet } from "react-helmet-async";
import { Link } from "react-router-dom";
import { ArrowLeft } from "lucide-react";
import { Button } from "@/components/ui/button";

const PrivacyPolicy = () => {
  return (
    <>
      <Helmet>
        <title>Política de Privacidade - ConnectHub</title>
        <meta
          name="description"
          content="Política de Privacidade do ConnectHub - Saiba como coletamos, usamos e protegemos seus dados."
        />
      </Helmet>

      <div className="min-h-screen bg-background">
        <div className="max-w-4xl mx-auto px-4 py-8">
          <Link to="/">
            <Button variant="ghost" className="mb-6">
              <ArrowLeft className="mr-2 h-4 w-4" />
              Voltar
            </Button>
          </Link>

          <h1 className="text-3xl font-bold text-foreground mb-8">
            Política de Privacidade
          </h1>

          <div className="prose prose-slate dark:prose-invert max-w-none space-y-6">
            <p className="text-muted-foreground">
              Última atualização: {new Date().toLocaleDateString("pt-BR")}
            </p>

            <section className="space-y-4">
              <h2 className="text-xl font-semibold text-foreground">
                1. Introdução
              </h2>
              <p className="text-muted-foreground">
                A ConnectHub ("nós", "nosso" ou "empresa") está comprometida em
                proteger sua privacidade. Esta Política de Privacidade explica
                como coletamos, usamos, divulgamos e protegemos suas informações
                quando você usa nosso aplicativo e serviços de mensagens
                integrados com plataformas Meta (WhatsApp Business, Instagram e
                Facebook Messenger).
              </p>
              <p className="text-muted-foreground">
                Ao usar nossos serviços, você concorda com a coleta e uso de
                informações de acordo com esta política.
              </p>
            </section>

            <section className="space-y-4">
              <h2 className="text-xl font-semibold text-foreground">
                2. Informações que Coletamos
              </h2>
              <p className="text-muted-foreground">
                Coletamos os seguintes tipos de informações:
              </p>

              <h3 className="text-lg font-medium text-foreground mt-4">
                2.1 Informações de Conta
              </h3>
              <ul className="list-disc pl-6 text-muted-foreground space-y-2">
                <li>Nome completo e nome de exibição</li>
                <li>Endereço de email</li>
                <li>Número de telefone</li>
                <li>Foto de perfil (opcional)</li>
                <li>Informações da empresa/organização</li>
              </ul>

              <h3 className="text-lg font-medium text-foreground mt-4">
                2.2 Dados das Plataformas Meta
              </h3>
              <p className="text-muted-foreground">
                Quando você conecta sua conta do WhatsApp Business, Instagram ou
                Facebook Messenger ao ConnectHub, coletamos:
              </p>
              <ul className="list-disc pl-6 text-muted-foreground space-y-2">
                <li>
                  Mensagens recebidas e enviadas através dessas plataformas
                </li>
                <li>
                  Informações de perfil público dos contatos que interagem com
                  você
                </li>
                <li>
                  Tokens de acesso para autenticação (armazenados de forma
                  criptografada)
                </li>
                <li>
                  IDs de páginas, contas comerciais e números de telefone
                  conectados
                </li>
                <li>
                  Mídia compartilhada nas conversas (imagens, vídeos, áudios,
                  documentos)
                </li>
              </ul>

              <h3 className="text-lg font-medium text-foreground mt-4">
                2.3 Dados de Contatos e Clientes
              </h3>
              <ul className="list-disc pl-6 text-muted-foreground space-y-2">
                <li>
                  Informações dos seus clientes e fornecedores cadastrados
                  manualmente
                </li>
                <li>Histórico de conversas e interações</li>
                <li>Notas e tags atribuídas às conversas</li>
              </ul>

              <h3 className="text-lg font-medium text-foreground mt-4">
                2.4 Dados de Uso
              </h3>
              <ul className="list-disc pl-6 text-muted-foreground space-y-2">
                <li>Logs de acesso e atividade na plataforma</li>
                <li>Informações do dispositivo e navegador</li>
                <li>Endereço IP</li>
              </ul>
            </section>

            <section className="space-y-4">
              <h2 className="text-xl font-semibold text-foreground">
                3. Como Usamos Suas Informações
              </h2>
              <p className="text-muted-foreground">
                Utilizamos suas informações para:
              </p>
              <ul className="list-disc pl-6 text-muted-foreground space-y-2">
                <li>
                  Fornecer e manter nossos serviços de mensagens unificadas
                </li>
                <li>
                  Processar e gerenciar conversas com seus clientes através do
                  WhatsApp, Instagram e Messenger
                </li>
                <li>
                  Sincronizar mensagens entre as plataformas Meta e nossa
                  interface
                </li>
                <li>
                  As respostas automatizadas disponibilizadas pela plataforma
                  ocorrem exclusivamente como consequência direta da interação
                  iniciada pelo próprio usuário, com o objetivo de dar
                  continuidade a solicitações feitas pelo usuário final.
                </li>
                <li>Melhorar e personalizar sua experiência</li>
                <li>
                  Enviar notificações importantes sobre o serviço
                </li>
                <li>
                  Gerar relatórios e análises sobre suas conversas
                </li>
                <li>
                  Cumprir obrigações legais e regulatórias
                </li>
                <li>
                  Prevenir fraudes e garantir a segurança da plataforma
                </li>
              </ul>

              <p className="text-muted-foreground mt-4">
                As mensagens enviadas por meio das integrações com WhatsApp
                Business API, Instagram ou Facebook Messenger ocorrem somente
                após ação, solicitação ou consentimento explícito do usuário
                final, não sendo realizado envio de mensagens não solicitadas ou
                disparos em massa.
              </p>
            </section>

            <section className="space-y-4">
              <h2 className="text-xl font-semibold text-foreground">
                4. Compartilhamento de Informações
              </h2>
              <p className="text-muted-foreground">
                Não vendemos, alugamos ou comercializamos suas informações
                pessoais. Compartilhamos dados apenas nas seguintes situações:
              </p>
              <ul className="list-disc pl-6 text-muted-foreground space-y-2">
                <li>
                  <strong>Meta Platforms:</strong> Compartilhamento estritamente
                  necessário para envio e recebimento de mensagens via APIs
                  oficiais.
                </li>
                <li>
                  <strong>Provedores de infraestrutura:</strong> Hospedagem,
                  banco de dados e serviços técnicos sob contrato de proteção de
                  dados.
                </li>
                <li>
                  <strong>Integrações autorizadas:</strong> Apenas quando
                  habilitadas pelo usuário.
                </li>
                <li>
                  <strong>Requisitos legais:</strong> Quando exigido por lei ou
                  ordem judicial.
                </li>
              </ul>
            </section>

            <section className="space-y-4">
              <h2 className="text-xl font-semibold text-foreground">
                5. Uso de Dados da Meta
              </h2>
              <ul className="list-disc pl-6 text-muted-foreground space-y-2">
                <li>
                  Dados das APIs da Meta são utilizados exclusivamente para
                  fornecer o serviço solicitado pelo usuário.
                </li>
                <li>
                  Não realizamos envio de mensagens sem interação prévia do
                  usuário final.
                </li>
                <li>
                  Não vendemos, licenciamos ou utilizamos dados para fins
                  publicitários.
                </li>
                <li>
                  Tokens de acesso são armazenados de forma criptografada.
                </li>
                <li>
                  O usuário pode revogar o acesso a qualquer momento nas
                  configurações da plataforma Meta.
                </li>
              </ul>
            </section>

            <section className="space-y-4">
              <h2 className="text-xl font-semibold text-foreground">
                6. Segurança dos Dados
              </h2>
              <ul className="list-disc pl-6 text-muted-foreground space-y-2">
                <li>Criptografia de dados em trânsito e em repouso</li>
                <li>Criptografia de credenciais e tokens</li>
                <li>Controles de acesso baseados em função (RBAC)</li>
                <li>Monitoramento contínuo de segurança</li>
                <li>Backups regulares</li>
                <li>Políticas de Row Level Security (RLS)</li>
              </ul>
            </section>

            <section className="space-y-4">
              <h2 className="text-xl font-semibold text-foreground">
                7. Seus Direitos (LGPD)
              </h2>
              <ul className="list-disc pl-6 text-muted-foreground space-y-2">
                <li>Acesso aos dados</li>
                <li>Correção</li>
                <li>Exclusão</li>
                <li>Portabilidade</li>
                <li>Revogação de consentimento</li>
                <li>Oposição</li>
              </ul>
            </section>

            <section className="space-y-4">
              <h2 className="text-xl font-semibold text-foreground">
                8. Retenção de Dados
              </h2>
              <ul className="list-disc pl-6 text-muted-foreground space-y-2">
                <li>Conta ativa: enquanto existir</li>
                <li>Mensagens: enquanto a conta estiver ativa</li>
                <li>Logs: 6 meses</li>
                <li>Dados fiscais: 5 anos</li>
              </ul>
            </section>

            <section className="space-y-4">
              <h2 className="text-xl font-semibold text-foreground">
                9. Exclusão de Dados
              </h2>
              <ul className="list-disc pl-6 text-muted-foreground space-y-2">
                <li>Configurações da conta</li>
                <li>Email: suporte@connecthub.cx</li>
                <li>
                  Página:{" "}
                  <a
                    href="/data-deletion"
                    className="text-primary hover:underline"
                  >
                    /data-deletion
                  </a>
                </li>
              </ul>
            </section>

            <section className="space-y-4">
              <h2 className="text-xl font-semibold text-foreground">
                10. Contato
              </h2>
              <ul className="list-none text-muted-foreground space-y-2">
                <li>Email: suporte@connecthub.cx</li>
                <li>DPO: dpo@connecthub.cx</li>
              </ul>
            </section>
          </div>
        </div>
      </div>
    </>
  );
};

export default PrivacyPolicy;
