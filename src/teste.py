# criar uma classe pessoa com nome e idade e uma funco Oi que retorna uma apresentação 
# criar uma classe funcionario que herda de pesoa e tem um metodo exibir salario proprio
# instanciar um objeto da classe funcionario e chamar o metodo de oi 
# e tbm chamar o meotodo proprio de exibir o salario


class Pessoa:
    def __init__(self,nome,idade):
        self.nome = nome
        self.idade = idade
    
    def oi(self):
        return f"Oi, meu nome é {self.nome} e tenho {self.idade} anos."

class Funcionario(Pessoa):
    def __init__(self,nome,idade,salario):
        super().__init__(nome,idade)
        self.salario = salario
    def exibir_salario(self):
        return f"Meu salário é {self.salario}."

f1 = Funcionario('João',30,5000)
print(f1.oi())
print(f1.exibir_salario())
