class User1 {
  firstName: string;
  lastname: string;
  email: string;

  constructor(firstName: string, lastName: string, email: string) {
    firstName = this.firstName;
    lastName = this.lastname;
    email = this.email;
  }
  get fullname(): string {
    return `${this.firstName} ${this.lastname}`;
  }

  doesEmailMatch(email: string): boolean {
    return this.email === email;
  }
}
