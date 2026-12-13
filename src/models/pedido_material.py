from src.models.material_escolar import MaterialEscolar

class MateriaisPedido:
    def __init__(self, *args: MaterialEscolar):
        self.__materiais = []
        for i in args:
            if not isinstance(i, MaterialEscolar):
                raise ValueError('Item inválido')
            else:
                self.__materiais.append(i)

    def retornarItens(self):
        return self.__materiais

    def adicionarItens(self, material):
        self.__materiais.append(material)
        return self.__materiais


